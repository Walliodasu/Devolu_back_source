"""Baseline « RAG vectoriel naïf » (CDC §2.9, `.claude/TODO.md` L8) : embeddings + recherche des
k passages les plus proches dans le même corpus juridique que Dévolu (`referentiel/citations.yaml`,
`referentiel/articles.yaml`), sans le graphe familial ni les résolveurs. Pari du CDC à vérifier :
retrouver le bon article ne suffit pas à calculer juste — la représentation, le rappel fiscal des
quinze ans et l'éclatement de l'assurance-vie entre deux régimes demandent d'appliquer une règle
sur plusieurs faits à la fois, pas seulement de la retrouver dans un texte.

TF-IDF plutôt qu'un modèle d'embeddings tiers (décision Q1, 0 € sans GCP) : c'est un « embedding »
au sens large (une représentation vectorielle du texte), suffisamment naïf pour être un baseline
honnête, sans dépendance ni clé API supplémentaire.

Cible de `poe eval-rag-vectoriel` (voir `pyproject.toml`) — mêmes prérequis que `llm_seul.py`.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from devolu.adapters.llm.router import LiteLLMRouter
from devolu.ports.llm import LLMRouter
from devolu.settings import get_settings
from eval.baselines.mesure import (
    ResultatBaseline,
    executer_baseline,
    extraire_montant,
    rapport_baseline,
)
from eval.baselines.recit import decrire_cas
from eval.schema import CasEval

_RACINE_REFERENTIEL = Path(__file__).parent.parent.parent / "referentiel"
_K = 5

_PATTERN_MOT = re.compile(r"[a-zàâäéèêëïîôöùûüç]+")


def _tokeniser(texte: str) -> list[str]:
    return _PATTERN_MOT.findall(texte.lower())


@dataclass(frozen=True)
class Passage:
    article_code: str
    texte: str


def charger_corpus() -> list[Passage]:
    """Le même corpus juridique que Dévolu (référentiel), jamais un corpus différent : la baseline
    doit échouer — ou réussir — sur un pied d'égalité documentaire avec le produit."""
    passages: list[Passage] = []

    citations: list[dict[str, Any]] = yaml.safe_load(
        (_RACINE_REFERENTIEL / "citations.yaml").read_text(encoding="utf-8")
    )
    passages.extend(Passage(article_code=c["article_code"], texte=c["extrait"]) for c in citations)

    articles: list[dict[str, Any]] = yaml.safe_load(
        (_RACINE_REFERENTIEL / "articles.yaml").read_text(encoding="utf-8")
    )
    passages.extend(Passage(article_code=a["code"], texte=a["libelle"]) for a in articles)

    return passages


class IndexTfIdf:
    """Un index TF-IDF minimal, en mémoire — pas de base vectorielle, le corpus (une soixantaine
    de passages) tient largement en mémoire pure Python."""

    def __init__(self, passages: list[Passage]) -> None:
        self._passages = passages
        tokens_par_passage = [_tokeniser(p.texte) for p in passages]
        self._nb_documents = len(passages)
        self._frequence_documentaire: Counter[str] = Counter()
        for tokens in tokens_par_passage:
            self._frequence_documentaire.update(set(tokens))
        self._vecteurs = [self._vecteur(tokens) for tokens in tokens_par_passage]

    def _idf(self, mot: str) -> float:
        frequence = self._frequence_documentaire.get(mot, 0)
        return math.log((1 + self._nb_documents) / (1 + frequence)) + 1

    def _vecteur(self, tokens: list[str]) -> dict[str, float]:
        frequence_terme = Counter(tokens)
        return {mot: compte * self._idf(mot) for mot, compte in frequence_terme.items()}

    @staticmethod
    def _cosinus(a: dict[str, float], b: dict[str, float]) -> float:
        communs = set(a) & set(b)
        if not communs:
            return 0.0
        produit_scalaire = sum(a[mot] * b[mot] for mot in communs)
        norme_a = math.sqrt(sum(v * v for v in a.values()))
        norme_b = math.sqrt(sum(v * v for v in b.values()))
        return produit_scalaire / (norme_a * norme_b)

    def top_k(self, requete: str, k: int) -> list[Passage]:
        vecteur_requete = self._vecteur(_tokeniser(requete))
        scores = [(self._cosinus(vecteur_requete, v), i) for i, v in enumerate(self._vecteurs)]
        scores.sort(key=lambda paire: paire[0], reverse=True)
        return [self._passages[i] for _, i in scores[:k]]


_GABARIT = (
    "Voici des extraits du droit français applicable, puis une situation de succession au "
    "{as_of}. Calcule le montant TOTAL des droits de succession dus, tous héritiers et "
    "bénéficiaires confondus.\n\nExtraits pertinents :\n{extraits}\n\nSituation :\n{recit}\n\n"
    "Réponds uniquement par le montant total en euros (un nombre), sans aucune explication."
)


def evaluer_cas(cas: CasEval, llm: LLMRouter, index: IndexTfIdf) -> ResultatBaseline:
    recit = decrire_cas(cas.entree)
    passages = index.top_k(recit, _K)
    extraits = "\n".join(f"- ({p.article_code}) {p.texte}" for p in passages)
    prompt = _GABARIT.format(as_of=cas.entree.as_of.isoformat(), extraits=extraits, recit=recit)
    reponse = llm.completion(alias="strong", prompt=prompt)
    return ResultatBaseline(
        cas=cas,
        reponse_brute=reponse,
        montant_obtenu=extraire_montant(reponse),
        montant_attendu=cas.attendu.total_droits,
    )


def main() -> None:
    llm = LiteLLMRouter(get_settings())
    index = IndexTfIdf(charger_corpus())
    resultats = executer_baseline(lambda cas, llm: evaluer_cas(cas, llm, index), llm)
    print(rapport_baseline("RAG vectoriel", resultats))


if __name__ == "__main__":
    main()
