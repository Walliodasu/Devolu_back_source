"""Implémentation réelle de `ports.llm.LLMRouter`, adossée à LiteLLM (décision Q1 — Gemini via une
clé Google AI Studio gratuite, jamais un service GCP payant).

Deux alias (`fast`/`strong`) plutôt qu'un nom de modèle en dur dans les nœuds : les deux pointent
le même modèle gratuit par défaut (voir `settings.py`), et changer de fournisseur ou de palier
reste une ligne de `.env`, jamais un redéploiement.

Cache disque persistant, clé `sha256(modèle + prompt)` : deux appels identiques (même modèle, même
prompt caractère pour caractère) renvoient la même réponse sans repasser par le réseau — ce qui
sert à la fois la reproductibilité (rejouer un cas donne le même texte) et la CI hors ligne (une
suite de tests qui a déjà peuplé le cache tourne sans clé API ni accès réseau).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import litellm

from devolu.ports.llm import AliasModele
from devolu.settings import Settings


class LiteLLMRouter:
    """Implémentation réelle. Lève l'exception de LiteLLM telle quelle en cas d'échec de l'appel —
    aux nœuds appelants de décider s'ils dégradent gracieusement (voir `agents/graph.py`)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._modeles: dict[AliasModele, str] = {
            "fast": settings.llm_model_fast,
            "strong": settings.llm_model_strong,
        }
        self._cache_dir = Path(settings.llm_cache_dir)

    def _chemin_cache(self, modele: str, prompt: str) -> Path:
        cle = hashlib.sha256(f"{modele}\n{prompt}".encode()).hexdigest()
        return self._cache_dir / f"{cle}.txt"

    def completion(self, *, alias: AliasModele, prompt: str) -> str:
        modele = self._modeles[alias]
        chemin_cache = self._chemin_cache(modele, prompt)
        if chemin_cache.exists():
            return chemin_cache.read_text(encoding="utf-8")

        cle_api = (
            self._settings.llm_api_key.get_secret_value()
            if self._settings.llm_api_key is not None
            else None
        )
        reponse = litellm.completion(
            model=modele,
            api_key=cle_api,
            messages=[{"role": "user", "content": prompt}],
        )
        texte: str = reponse.choices[0].message.content or ""

        self._cache_dir.mkdir(parents=True, exist_ok=True)
        chemin_cache.write_text(texte, encoding="utf-8")
        return texte
