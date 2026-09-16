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
_SEPARATEURS = ".,\N{NO-BREAK SPACE} " + _ESPACE_INSECABLE_FINE
_PATTERN_NOMBRE = re.compile(r"\d(?:[" + re.escape(_SEPARATEURS) + r"]?\d)*")


def _normaliser_montant(brut: str) -> str:
    """Résout l'ambiguïté entre séparateur de milliers et séparateur décimal — un LLM peut
    répondre selon la convention anglaise (`,` milliers, `.` décimal), française/européenne (`.`
    ou un espace pour les milliers, `,` décimal) ou sans aucun séparateur. `_PATTERN_NOMBRE`
    capture le nombre entier avec tous ses séparateurs (ex. `"31.388,70"`, `"31,388.70"`,
    `"1.234.567,89"`) ; cette fonction décide ensuite lequel, s'il y en a un, est le séparateur
    décimal : le dernier de la chaîne, mais seulement s'il est suivi d'exactement 1 ou 2 chiffres
    — un montant en euros n'a jamais plus de deux décimales, donc un groupe de 3 chiffres ou plus
    après le dernier séparateur est nécessairement un regroupement de milliers, jamais une
    décimale (ex. `"12.345"` → `12345`, pas `12.345`). Tout séparateur antérieur est alors un
    regroupement de milliers, quel que soit son symbole."""
    positions_separateurs = [i for i, c in enumerate(brut) if c in _SEPARATEURS]
    if not positions_separateurs:
        return brut
    dernier = positions_separateurs[-1]
    chiffres_apres = len(brut) - dernier - 1
    if chiffres_apres not in (1, 2):
        return "".join(c for c in brut if c.isdigit())
    partie_entiere = "".join(c for c in brut[:dernier] if c.isdigit())
    partie_decimale = brut[dernier + 1 :]
    return f"{partie_entiere}.{partie_decimale}"


def extraire_montant(reponse: str) -> Decimal | None:
    """Le premier nombre trouvé dans la réponse libre du LLM — les deux gabarits de prompt des
    baselines demandent explicitement « uniquement le montant total », donc le premier nombre
    trouvé est censé être la réponse. Limite assumée, non corrigée : si le LLM n'obéit pas à cette
    consigne et fait précéder le montant d'un autre nombre (une année, un taux...), cette fonction
    extrait ce nombre incident plutôt que le montant — un choix délibéré de ne pas deviner lequel
    des nombres présents est le bon (voir `.claude/TODO.md`, L8, vérification indépendante) ; en
    pratique, `ResultatBaseline.reponse_brute` conserve la réponse complète pour un audit manuel."""
    correspondance = _PATTERN_NOMBRE.search(reponse)
    if correspondance is None:
        return None
    brut = _normaliser_montant(correspondance.group(0))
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
