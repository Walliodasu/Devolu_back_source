"""Sélection bitemporelle (`domain.referentiel.bitemporel_select.visible`) — le mécanisme central
derrière toute lecture datée du référentiel (décision D9).

Le plan prévoyait de tester ce mécanisme via un cas réel : « deux `as_of` de part et d'autre du
1ᵉʳ janvier 2026 donnent deux abattements différents pour le bel-enfant ». La vérification
juridique de la phase P1 a conclu (ADR-015) que l'article censé porter ce changement n'est en fait
pas en vigueur — il n'y a donc pas de second exemplaire réel à charger pour ce cas. Ce fichier
teste le mécanisme lui-même avec des objets construits à la main, indépendamment de tout YAML :
c'est plus direct, et ça n'a pas besoin d'attendre qu'une vraie réforme change une valeur du
référentiel pour être exercé.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from devolu.domain.referentiel.bitemporel_select import visible
from devolu.domain.values import Bitemporel


@dataclass(frozen=True, slots=True)
class _RegleFictive:
    """Un type minimal, sans rapport avec le référentiel réel, pour prouver que `visible` ne
    dépend d'aucun type particulier — seulement de la présence d'un `bitemporel`."""

    valeur: str
    bitemporel: Bitemporel


def _regle(valeur: str, valid_from: date, valid_to: date | None) -> _RegleFictive:
    return _RegleFictive(
        valeur=valeur,
        bitemporel=Bitemporel(
            valid_from=valid_from, valid_to=valid_to, recorded_at=datetime(2026, 1, 1)
        ),
    )


def test_deux_as_of_de_part_et_dautre_dune_reforme_donnent_deux_versions() -> None:
    """Le cas que le plan visait à l'origine, rejoué avec une réforme fictive plutôt qu'un article
    dont l'existence s'est révélée incertaine : avant le changement, l'ancienne version ; à partir
    du changement (borne incluse, cf. `Bitemporel.visible_a`), la nouvelle."""
    ancienne = _regle("1594", valid_from=date(2013, 1, 1), valid_to=date(2026, 1, 1))
    nouvelle = _regle("15932", valid_from=date(2026, 1, 1), valid_to=None)
    versions = [ancienne, nouvelle]

    assert visible(versions, date(2025, 12, 31)) is ancienne
    assert visible(versions, date(2026, 1, 1)) is nouvelle
    assert visible(versions, date(2026, 9, 15)) is nouvelle


def test_aucun_candidat_visible_retourne_none() -> None:
    future = _regle("2000", valid_from=date(2030, 1, 1), valid_to=None)
    assert visible([future], date(2026, 9, 15)) is None


def test_liste_vide_retourne_none() -> None:
    assert visible([], date(2026, 9, 15)) is None


def test_ordre_de_la_liste_ne_cree_pas_dambiguite_hors_chevauchement() -> None:
    """Les versions réelles du référentiel ne se chevauchent jamais dans le temps (une réforme
    ferme l'ancienne version le jour où la nouvelle s'ouvre) : peu importe l'ordre de la liste,
    au plus une seule est visible à une date donnée."""
    ancienne = _regle("A", valid_from=date(2020, 1, 1), valid_to=date(2025, 1, 1))
    nouvelle = _regle("B", valid_from=date(2025, 1, 1), valid_to=None)

    assert visible([ancienne, nouvelle], date(2024, 1, 1)) is ancienne
    assert visible([nouvelle, ancienne], date(2024, 1, 1)) is ancienne
    assert visible([ancienne, nouvelle], date(2026, 1, 1)) is nouvelle
    assert visible([nouvelle, ancienne], date(2026, 1, 1)) is nouvelle
