"""Le citateur — déterministe (décision D8) : **tout nombre présent dans le texte rédigé doit
apparaître dans les `LigneCalcul`** — comme montant, ou dans leur texte (article, libellé, détail,
date de version) — sinon la phrase qui le porte est supprimée. Le LLM n'intervient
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
# Fin de phrase : un point, sauf derrière les abréviations des citations (« C. civ. art. 757 »,
# « al. 2 ») — la version précédente coupait là, et le fragment « art. 734) » était ensuite
# supprimé faute de montant égal à 734 : presque toute phrase sourcée disparaissait du rapport.
_PATTERN_PHRASE = re.compile(r"(?<!\bC\.)(?<!\bciv\.)(?<!\bart\.)(?<!\bal\.)(?<=[.!?])\s+")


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


def _sourcee(nombre: Decimal, nombres_connus: Sequence[Decimal]) -> bool:
    return any(abs(nombre - connu) < _TOLERANCE for connu in nombres_connus)


def _nombres_connus(lignes: Sequence[LigneCalcul]) -> list[Decimal]:
    """Les montants, plus chaque nombre écrit dans le texte des lignes : numéro d'article (« 734 »),
    borne ou taux de tranche (« 15 932 », « 20 % »), âge, fraction, date de version. Un nombre cité
    tel que la trace l'écrit est sourcé ; un nombre absent de toute la trace ne l'est pas."""
    connus = [ligne.montant for ligne in lignes]
    for ligne in lignes:
        texte = (
            f"{ligne.article} {ligne.libelle} {ligne.detail} {ligne.article_version.isoformat()}"
        )
        connus.extend(_extraire_nombres(texte.replace("-", " ")))
    return connus


def citer(brouillon: str, lignes: Sequence[LigneCalcul]) -> str:
    """Ne conserve que les phrases dont **tous** les nombres figurent dans la trace du calcul (voir
    `_nombres_connus`) — une phrase sans aucun chiffre n'affirme rien à vérifier et est toujours
    conservée (ex. une phrase de transition ou d'avertissement légal). Les paragraphes du brouillon
    sont conservés : le filtrage se fait paragraphe par paragraphe."""
    return _filtrer(brouillon, lignes)[0]


def _filtrer(brouillon: str, lignes: Sequence[LigneCalcul]) -> tuple[str, bool]:
    """Le texte retenu, et si au moins une phrase a été supprimée — distinct d'une simple
    différence de texte, que la normalisation des espaces suffirait à produire."""
    connus = _nombres_connus(lignes)
    supprimee = False
    paragraphes: list[str] = []
    for paragraphe in re.split(r"\n\s*\n", brouillon.strip()):
        phrases = _decouper_phrases(" ".join(paragraphe.split()))
        phrases_retenues = [
            phrase
            for phrase in phrases
            if all(_sourcee(nombre, connus) for nombre in _extraire_nombres(phrase))
        ]
        supprimee = supprimee or len(phrases_retenues) < len(phrases)
        if phrases_retenues:
            paragraphes.append(" ".join(phrases_retenues))
    return "\n\n".join(paragraphes), supprimee


def citator(state: SimulationState) -> SimulationState:
    brouillon = state.get("brouillon") or ""
    lignes = lignes_disponibles(state)
    texte_verifie, supprimee = _filtrer(brouillon, lignes)
    iterations = state.get("iterations_citator", 0)

    if supprimee and iterations < MAX_ITERATIONS:
        # Au moins une phrase a été supprimée : on redonne sa chance au rédacteur (boucle
        # `citator → redactor`), borné comme la boucle d'élicitation.
        return {**state, "brouillon": None, "iterations_citator": iterations + 1}

    return {**state, "rapport_final": texte_verifie, "termine": True}
