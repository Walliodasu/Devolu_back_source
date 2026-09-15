"""Traçabilité : `LigneCalcul` et `Preuve`.

Principe absolu du projet (voir CLAUDE.md) : une fonction qui produit un montant produit aussi ses
lignes de calcul, dans la même valeur de retour — la traçabilité n'est pas ajoutée après coup ni
déduite d'un log. Ces types sont volontairement proches du schéma de sortie de l'API (CDC §2.7) :
ils en seront la source directe à partir de la phase P5, quand les résolveurs (P4) commenceront à
les produire.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

TypeOperation = Literal["abattement", "tranche", "exoneration", "rappel", "demembrement", "constat"]


@dataclass(frozen=True, slots=True)
class LigneCalcul:
    """Une ligne du détail d'un calcul, sourcée jusqu'à l'article de loi qui la fonde."""

    libelle: str
    montant: Decimal
    operation: TypeOperation
    article: str  # ex. "CGI art. 779, I"
    article_version: date  # date d'effet de la version de l'article appliquée
    detail: str  # ex. "20 % de 32 000 € (tranche 15 932 - 552 324)"
    url_source: str | None = None


@dataclass(frozen=True, slots=True)
class Preuve:
    """Le sous-graphe de preuve d'un résultat : les lignes de calcul qui le fondent, dans l'ordre
    où elles ont été produites. C'est cet objet que l'écran d'explication (UC-04, phase P6+)
    affiche."""

    lignes: tuple[LigneCalcul, ...]

    def total(self) -> Decimal:
        """Somme des montants des lignes. Sert de garde-fou aux résolveurs : dans la plupart des
        cas, ce total doit reconstituer le montant final produit — c'est aux tests de chaque
        résolveur de vérifier cette égalité, ce type ne fait qu'exposer l'outil."""
        return sum((ligne.montant for ligne in self.lignes), start=Decimal("0"))
