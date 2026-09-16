"""Utilitaires partagés par les deux baselines (`llm_seul.py`, `rag_vectoriel.py`) : extraire un
montant de la réponse libre d'un LLM, et le comparer au résultat attendu du jeu de référence — même
bar que Dévolu lui-même (« au centime », voir `eval/harness.py`), pour que la comparaison du
tableau final (CDC §2.9) soit à armes égales.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from devolu.ports.llm import LLMRouter
from eval.harness import charger_cas
from eval.schema import CasEval

_ESPACE_INSECABLE_FINE = chr(0x202F)
_PATTERN_NOMBRE = re.compile(r"\d[\d\s" + _ESPACE_INSECABLE_FINE + r"]*(?:[.,]\d+)?")


def extraire_montant(reponse: str) -> Decimal | None:
    """Le premier nombre trouvé dans la réponse libre du LLM — les deux gabarits de prompt des
    baselines demandent explicitement « uniquement le montant total », donc le premier nombre
    trouvé est la réponse, jamais un nombre incident."""
    correspondance = _PATTERN_NOMBRE.search(reponse)
    if correspondance is None:
        return None
    brut = correspondance.group(0).replace(" ", "").replace(_ESPACE_INSECABLE_FINE, "")
    brut = brut.replace(",", ".")
    try:
        return Decimal(brut)
    except InvalidOperation:
        return None


@dataclass(frozen=True)
class ResultatBaseline:
    cas: CasEval
    reponse_brute: str
    montant_obtenu: Decimal | None
    montant_attendu: Decimal

    @property
    def correct(self) -> bool:
        return self.montant_obtenu == self.montant_attendu


def executer_baseline(
    evaluer_un_cas: Callable[[CasEval, LLMRouter], ResultatBaseline], llm: LLMRouter
) -> list[ResultatBaseline]:
    """Rejoue une baseline sur les cas `verifie` du jeu de référence — jamais les cas
    `a_verifier` (même exclusion que `poe eval`, voir `eval/harness.py` : le score ne doit jamais
    se gonfler d'un cas dont l'issue légale reste elle-même incertaine)."""
    return [evaluer_un_cas(cas, llm) for cas in charger_cas() if cas.statut == "verifie"]


def rapport_baseline(nom: str, resultats: Iterable[ResultatBaseline]) -> str:
    resultats = list(resultats)
    corrects = sum(1 for r in resultats if r.correct)
    lignes = [
        f"# Baseline « {nom} »",
        "",
        f"**Score : {corrects}/{len(resultats)} au centime.**",
        "",
    ]
    lignes.append("| Cas | Résultat | Attendu | Obtenu |")
    lignes.append("|---|---|---|---|")
    for r in resultats:
        etat = "✅" if r.correct else "❌"
        lignes.append(f"| `{r.cas.id}` | {etat} | {r.montant_attendu} € | {r.montant_obtenu} € |")
    return "\n".join(lignes)
