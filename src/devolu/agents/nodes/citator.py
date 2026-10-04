"""Le citateur — déterministe (décision D8) : **tout nombre présent dans le texte rédigé doit
apparaître dans la trace du calcul**, sinon la phrase qui le porte est supprimée. Le LLM
n'intervient plus à ce stade : vérifier qu'une affirmation est sourcée est un contrôle, jamais une
reformulation.

Un nombre est comparé **selon son unité** :
- suivi de « € » (ou « euro(s) ») : il doit égaler un montant du moteur (`LigneCalcul.montant`, ou
  un résultat de `redactor.montants_de_synthese`), ou un montant écrit en euros dans le texte d'une
  ligne (borne de tranche « 8 072 € », base « 500 000 € ») ;
- suivi de « % » : il doit être un taux écrit dans la trace (« 20 % ») ;
- sans unité : un montant, ou n'importe quel nombre écrit dans la trace — numéro d'article
  (« 734 », « 796-0 bis »), fraction (« 1/4 »), âge.
Les nombres de la trace sont extraits champ par champ (article, libellé, détail), découpés sur
« - » et « / » : concaténer les champs fusionnait des chiffres voisins (« CGI-796-0-bis » lu 7960,
« 1/4 » suivi de la date lu 420260915) — trouvé en vérification indépendante.

Risque résiduel assumé : un montant inventé égal à un montant en euros écrit dans la trace (une
borne de tranche, typiquement) passerait. C'est le prix de pouvoir citer le barème ; un montant
sans rapport avec la trace, un numéro d'article présenté comme des euros (« 734 € ») ou un taux
inventé restent supprimés. Seconde limite connue : une unité détachée du nombre (« 734 (€) »)
n'est pas rattachée, et le nombre est alors jugé comme un nombre sans unité.

Écart assumé vs le CDC (voir `.claude/TODO.md`, P6) : la vérification porte sur la correspondance
numérique phrase par phrase, pas sur un pointage explicite vers un nœud `Citation` du sous-graphe
de preuve (UC-04) — ce second niveau appartient à l'explorateur public (`L6 compléments`, hors
périmètre P6, voir §0 ter).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Literal

from devolu.agents.nodes.redactor import lignes_disponibles, montants_de_synthese
from devolu.agents.state import SimulationState
from devolu.domain.trace import LigneCalcul

MAX_ITERATIONS = 2

_TOLERANCE = Decimal("0.01")
_ESPACES_INTERNES = " " + chr(0xA0) + chr(0x202F)

Unite = Literal["€", "%", "inconnue"] | None

# Un nombre et son unité éventuelle, placée après (« 734 € », « 3 pour cent ») ou avant (« €734 »,
# « EUR 734 »). Nombre : un groupement par points (« 3.000.000 »), lu en entier — sans quoi
# « 3.000.000 € » se lisait 3 et 0, deux nombres connus — ou des chiffres groupés par espaces
# (ordinaire, insécable, fine), décimale à la virgule ou au point. Un multiplicateur (« k€ »,
# « 15 mille euros », « 2 millions d'euros ») ou un pour-mille rend l'unité « inconnue », jamais
# sourcée : la phrase est supprimée plutôt que de recalculer un nombre multiplié. Contournements
# trouvés en contre-vérification indépendante.
_PATTERN_NOMBRE = re.compile(
    r"(?P<avant>(?:€|\beur\b)\s*)?"
    r"(?P<nombre>\d{1,3}(?:\.\d{3})+(?![\d.,])|\d[\d" + _ESPACES_INTERNES + r"]*(?:[.,]\d+)?)"
    r"\s*(?P<unite>"
    r"(?:k|m|md|mds)\s*€|(?:mille|millions?|milliards?)\b|‰"  # multiplicateurs : inconnue
    r"|€|eur(?:os?)?\b"
    r"|%|\uff05|pour\s*cent\b|pourcent\b|p\.\s*100\b"
    r")?",
    re.IGNORECASE,
)
_UNITES_INCONNUES = re.compile(r"^(?:(?:k|m|md|mds)\s*€|mille|millions?|milliards?|‰)$", re.I)
_UNITES_POURCENT = re.compile(r"^(?:%|\uff05|pour\s*cent|pourcent|p\.\s*100)$", re.I)
# Fin de phrase : un point, sauf derrière les abréviations des citations (« C. civ. art. 757 »,
# « al. 2 ») — coupée là, la phrase perdait son numéro d'article dans un fragment à part.
_PATTERN_PHRASE = re.compile(
    r"(?<!\bC\.)(?<!\bciv\.)(?<!\bart\.)(?<!\bal\.)(?<!\bp\.)(?<=[.!?])\s+"
)


def _extraire_nombres(texte: str) -> list[tuple[Decimal, Unite]]:
    nombres: list[tuple[Decimal, Unite]] = []
    for correspondance in _PATTERN_NOMBRE.finditer(texte):
        brut = correspondance.group("nombre").strip()
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", brut):
            brut = brut.replace(".", "")
        for espace in _ESPACES_INTERNES:
            brut = brut.replace(espace, "")
        unite_brute = correspondance.group("unite")
        unite: Unite = None
        if unite_brute is not None and _UNITES_INCONNUES.match(unite_brute):
            unite = "inconnue"
        elif unite_brute is not None and _UNITES_POURCENT.match(unite_brute):
            unite = "%"
        elif unite_brute is not None or correspondance.group("avant") is not None:
            unite = "€"
        try:
            nombres.append((Decimal(brut.replace(",", ".")), unite))
        except InvalidOperation:
            continue
    return nombres


@dataclass
class _Connus:
    montants: list[Decimal] = field(default_factory=list)
    euros_ecrits: list[Decimal] = field(default_factory=list)
    taux_ecrits: list[Decimal] = field(default_factory=list)
    nombres_ecrits: list[Decimal] = field(default_factory=list)

    def source(self, nombre: Decimal, unite: Unite) -> bool:
        if unite == "inconnue":
            return False
        if unite == "€":
            candidats: Iterable[Decimal] = (*self.montants, *self.euros_ecrits)
        elif unite == "%":
            candidats = self.taux_ecrits
        else:
            candidats = (*self.montants, *self.nombres_ecrits)
        return any(abs(nombre - connu) < _TOLERANCE for connu in candidats)


def _nombres_connus(
    lignes: Sequence[LigneCalcul], montants_supplementaires: Sequence[Decimal]
) -> _Connus:
    connus = _Connus(montants=[ligne.montant for ligne in lignes] + list(montants_supplementaires))
    for ligne in lignes:
        for champ in (ligne.article, ligne.libelle, ligne.detail):
            for morceau in re.split(r"[-/]", champ):
                for nombre, unite in _extraire_nombres(morceau):
                    connus.nombres_ecrits.append(nombre)
                    if unite == "€":
                        connus.euros_ecrits.append(nombre)
                    elif unite == "%":
                        connus.taux_ecrits.append(nombre)
    return connus


def _decouper_phrases(texte: str) -> list[str]:
    return [phrase for phrase in _PATTERN_PHRASE.split(texte.strip()) if phrase]


def citer(
    brouillon: str,
    lignes: Sequence[LigneCalcul],
    montants_supplementaires: Sequence[Decimal] = (),
) -> str:
    """Ne conserve que les phrases dont **tous** les nombres sont sourcés (voir la docstring du
    module) — une phrase sans aucun chiffre n'affirme rien à vérifier et est toujours conservée.
    Les paragraphes du brouillon sont conservés : le filtrage se fait paragraphe par paragraphe."""
    return _filtrer(brouillon, lignes, montants_supplementaires)[0]


def _filtrer(
    brouillon: str,
    lignes: Sequence[LigneCalcul],
    montants_supplementaires: Sequence[Decimal],
) -> tuple[str, bool]:
    """Le texte retenu, et si au moins une phrase a été supprimée — distinct d'une simple
    différence de texte, que la normalisation des espaces suffirait à produire."""
    connus = _nombres_connus(lignes, montants_supplementaires)
    supprimee = False
    paragraphes: list[str] = []
    for paragraphe in re.split(r"\n\s*\n", brouillon.strip()):
        phrases = _decouper_phrases(" ".join(paragraphe.split()))
        phrases_retenues = [
            phrase
            for phrase in phrases
            if all(connus.source(nombre, unite) for nombre, unite in _extraire_nombres(phrase))
        ]
        supprimee = supprimee or len(phrases_retenues) < len(phrases)
        if phrases_retenues:
            paragraphes.append(" ".join(phrases_retenues))
    return "\n\n".join(paragraphes), supprimee


def citator(state: SimulationState) -> SimulationState:
    brouillon = state.get("brouillon") or ""
    lignes = lignes_disponibles(state)
    synthese = [montant for _, montant in montants_de_synthese(state)]
    texte_verifie, supprimee = _filtrer(brouillon, lignes, synthese)
    iterations = state.get("iterations_citator", 0)

    if supprimee and iterations < MAX_ITERATIONS:
        # Au moins une phrase a été supprimée : on redonne sa chance au rédacteur (boucle
        # `citator → redactor`), borné comme la boucle d'élicitation.
        return {**state, "brouillon": None, "iterations_citator": iterations + 1}

    return {**state, "rapport_final": texte_verifie, "termine": True}
