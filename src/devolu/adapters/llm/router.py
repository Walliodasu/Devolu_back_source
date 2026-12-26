"""Implémentation réelle de `ports.llm.LLMRouter`, adossée à LiteLLM (décision Q1 — Gemini via une
clé Google AI Studio gratuite, jamais un service GCP payant).

Deux alias (`fast`/`strong`) plutôt qu'un nom de modèle en dur dans les nœuds : les deux pointent
le même modèle gratuit par défaut (voir `settings.py`), et changer de fournisseur ou de palier
reste une ligne de `.env`, jamais un redéploiement. Sur AWS, ces alias désignent un modèle Amazon
Bedrock (`bedrock/converse/…`) et `llm_api_key` reste vide : c'est le rôle IAM qui authentifie.

Cache disque persistant, clé `sha256(modèle + prompt)` : deux appels identiques (même modèle, même
prompt caractère pour caractère) renvoient la même réponse sans repasser par le réseau — ce qui
sert à la fois la reproductibilité (rejouer un cas donne le même texte) et la CI hors ligne (une
suite de tests qui a déjà peuplé le cache tourne sans clé API ni accès réseau).
"""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path

import litellm
from litellm.exceptions import (
    APIConnectionError,
    InternalServerError,
    RateLimitError,
    ServiceUnavailableError,
    Timeout,
)

from devolu.ports.llm import AliasModele
from devolu.settings import Settings

# Erreurs transitoires du palier gratuit Gemini (constatées en conditions réelles : `gemini-flash-
# latest` renvoie régulièrement un 503 « experiencing high demand » sous charge, jamais une erreur
# permanente) — jamais une erreur d'authentification ou de requête malformée, qui doit échouer
# immédiatement plutôt que masquer une vraie cause derrière des tentatives inutiles.
_ERREURS_TRANSITOIRES: tuple[type[Exception], ...] = (
    ServiceUnavailableError,
    RateLimitError,
    Timeout,
    APIConnectionError,
    InternalServerError,
)
_TENTATIVES_MAX = 4
_DELAI_INITIAL_SECONDES = 1.0
# Le palier gratuit limite à 5 requêtes par minute et par modèle, et son refus (429) indique le
# délai à respecter (`"retryDelay": "12s"`). Les délais exponentiels ci-dessus (1, 2, 4 s)
# abandonnaient avant : constaté en générant `eval/rapport.md`. Ce délai est donc respecté, borné
# pour qu'une conversation ne reste jamais suspendue plus d'une minute sur une seule tentative.
_MOTIF_DELAI_IMPOSE = re.compile(r'"?retryDelay"?\s*:\s*"(\d+(?:\.\d+)?)s"')
_DELAI_IMPOSE_MAX_SECONDES = 60.0


def _delai_avant_reprise(erreur: Exception, tentative: int) -> float:
    delai: float = _DELAI_INITIAL_SECONDES * 2.0 ** (tentative - 1)
    if isinstance(erreur, RateLimitError):
        impose = _MOTIF_DELAI_IMPOSE.search(str(erreur))
        if impose is not None:
            delai = max(delai, min(float(impose.group(1)) + 1, _DELAI_IMPOSE_MAX_SECONDES))
    return delai


class LiteLLMRouter:
    """Implémentation réelle. Lève l'exception de LiteLLM telle quelle en cas d'échec de l'appel —
    aux nœuds appelants de décider s'ils dégradent gracieusement (voir `agents/graph.py`)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._modeles: dict[AliasModele, str] = {
            "fast": settings.llm_model_fast,
            "strong": settings.llm_model_strong,
        }
        self._cache_dir = Path(settings.llm_cache_dir) if settings.llm_cache_dir else None

    def _chemin_cache(self, modele: str, prompt: str) -> Path | None:
        if self._cache_dir is None:
            return None
        cle = hashlib.sha256(f"{modele}\n{prompt}".encode()).hexdigest()
        return self._cache_dir / f"{cle}.txt"

    def completion(self, *, alias: AliasModele, prompt: str) -> str:
        modele = self._modeles[alias]
        chemin_cache = self._chemin_cache(modele, prompt)
        if chemin_cache is not None and chemin_cache.exists():
            return chemin_cache.read_text(encoding="utf-8")

        cle_api = (
            self._settings.llm_api_key.get_secret_value()
            if self._settings.llm_api_key is not None
            else None
        )
        texte = self._completer_avec_reprise(modele, cle_api, prompt)

        if chemin_cache is not None:
            chemin_cache.parent.mkdir(parents=True, exist_ok=True)
            chemin_cache.write_text(texte, encoding="utf-8")
        return texte

    def _completer_avec_reprise(self, modele: str, cle_api: str | None, prompt: str) -> str:
        """Jusqu'à `_TENTATIVES_MAX` essais avec délai croissant sur une erreur transitoire — la
        dernière exception est relevée telle quelle si toutes les tentatives échouent, jamais
        absorbée silencieusement."""
        for tentative in range(1, _TENTATIVES_MAX + 1):
            try:
                reponse = litellm.completion(
                    model=modele,
                    api_key=cle_api,
                    messages=[{"role": "user", "content": prompt}],
                )
                return str(reponse.choices[0].message.content or "")
            except _ERREURS_TRANSITOIRES as erreur:
                if tentative == _TENTATIVES_MAX:
                    raise
                time.sleep(_delai_avant_reprise(erreur, tentative))
        raise AssertionError("boucle de reprise mal formée : aucune issue atteinte")
