"""Horloge injectable.

Aucun `date.today()` ni `datetime.now()` direct dans `domain/` (déterminisme, voir CLAUDE.md) :
toute date courante transite par ce port. `HorlogeFixe` est l'implémentation utilisée par les
tests ; une implémentation « réelle » (qui appelle effectivement l'horloge système) vivra dans
`adapters/` à partir de la phase où l'API en aura besoin (P5).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol


class Clock(Protocol):
    """Port : source du temps courant."""

    def aujourdhui(self) -> date: ...

    def maintenant(self) -> datetime: ...


class HorlogeFixe:
    """Horloge figée à une date/heure donnée, injectée à la construction — pour des tests et des
    simulations reproductibles (NFR Déterminisme)."""

    def __init__(self, date_fixe: date, heure_fixe: datetime | None = None) -> None:
        self._date = date_fixe
        self._heure = heure_fixe or datetime.combine(date_fixe, datetime.min.time())

    def aujourdhui(self) -> date:
        return self._date

    def maintenant(self) -> datetime:
        return self._heure
