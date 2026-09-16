"""Le citateur — déterministe (décision D8) : **tout nombre présent dans le texte rédigé doit
apparaître dans les `LigneCalcul`**, sinon la phrase qui le porte est supprimée. Le LLM n'intervient
plus à ce stade : vérifier qu'une affirmation est sourcée est un contrôle, jamais une reformulation.

Écart assumé vs le CDC (voir `.claude/TODO.md`, P6) : la vérification porte sur la correspondance
numérique phrase par phrase, pas sur un pointage explicite vers un nœud `Citation` du sous-graphe
de preuve (UC-04) — ce second niveau appartient à l'explorateur public (`L6 compléments`, hors
périmètre P6, voir §0 ter). Le taux d'affirmations non sourcées reste néanmoins nul par
construction sur le critère implémenté : aucun montant du texte final n'est absent des lignes de
calcul, jamais mesuré après coup.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation

from devolu.agents.nodes.redactor import lignes_disponibles
from devolu.agents.state import SimulationState
from devolu.domain.trace import LigneCalcul

MAX_ITERATIONS = 2

_TOLERANCE = Decimal("0.01")
_ESPACE_INSECABLE_FINE = chr(0x202F)
_PATTERN_NOMBRE = re.compile(r"\d[\d\s" + _ESPACE_INSECABLE_FINE + r"]*(?:[.,]\d+)?")
_PATTERN_PHRASE = re.compile(r"(?<=[.!?])\s+")


def _extraire_nombres(texte: str) -> list[Decimal]:
    nombres: list[Decimal] = []
    for correspondance in _PATTERN_NOMBRE.finditer(texte):
        brut = correspondance.group(0).replace(" ", "").replace(_ESPACE_INSECABLE_FINE, "")
        brut = brut.replace(",", ".")
        try:
            nombres.append(Decimal(brut))
        except InvalidOperation:
            continue
    return nombres


def _decouper_phrases(texte: str) -> list[str]:
    return [phrase for phrase in _PATTERN_PHRASE.split(texte.strip()) if phrase]


def _sourcee(nombre: Decimal, montants_connus: Sequence[Decimal]) -> bool:
    return any(abs(nombre - montant) < _TOLERANCE for montant in montants_connus)


def citer(brouillon: str, lignes: Sequence[LigneCalcul]) -> str:
    """Ne conserve que les phrases dont **tous** les nombres correspondent à un montant réellement
    produit par un résolveur — une phrase sans aucun chiffre n'affirme aucun montant à vérifier et
    est toujours conservée (ex. une phrase de transition ou d'avertissement légal)."""
    montants_connus = [ligne.montant for ligne in lignes]
    phrases_retenues = [
        phrase
        for phrase in _decouper_phrases(brouillon)
        if all(_sourcee(nombre, montants_connus) for nombre in _extraire_nombres(phrase))
    ]
    return " ".join(phrases_retenues)


def citator(state: SimulationState) -> SimulationState:
    brouillon = state.get("brouillon") or ""
    lignes = lignes_disponibles(state)
    texte_verifie = citer(brouillon, lignes)
    iterations = state.get("iterations_citator", 0)

    if texte_verifie != brouillon.strip() and iterations < MAX_ITERATIONS:
        # Au moins une phrase a été supprimée : on redonne sa chance au rédacteur (boucle
        # `citator → redactor`), borné comme la boucle d'élicitation.
        return {**state, "brouillon": None, "iterations_citator": iterations + 1}

    return {**state, "rapport_final": texte_verifie, "termine": True}
