"""Traçabilité (`domain.trace`) — `LigneCalcul` et `Preuve`.

Aucun résolveur ne produit encore ces objets (ils arrivent en P4) : ce test vérifie le type
lui-même, indépendamment de qui le construira plus tard.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from devolu.domain.trace import LigneCalcul, Preuve


def _ligne(libelle: str, montant: str, operation: str = "tranche") -> LigneCalcul:
    return LigneCalcul(
        libelle=libelle,
        montant=Decimal(montant),
        operation=operation,  # type: ignore[arg-type]
        article="CGI art. 777, Tableau I",
        article_version=date(2026, 9, 15),
        detail=f"{libelle} : {montant} €",
    )


def test_ligne_calcul_porte_sa_source() -> None:
    ligne = _ligne("Tranche 0 - 8 072 € à 5 %", "403.60", operation="tranche")
    assert ligne.montant == Decimal("403.60")
    assert ligne.article == "CGI art. 777, Tableau I"
    assert ligne.article_version == date(2026, 9, 15)
    assert ligne.url_source is None


def test_preuve_total_reconstitue_le_montant() -> None:
    lignes = (
        _ligne("Tranche 1", "403.60"),
        _ligne("Tranche 2", "403.70"),
        _ligne("Tranche 3", "573.45"),
        _ligne("Tranche 4", "14313.60"),
    )
    preuve = Preuve(lignes=lignes)
    assert preuve.total() == Decimal("15694.35")  # exactement le cas 01 du jeu de référence


def test_preuve_vide_a_un_total_nul() -> None:
    assert Preuve(lignes=()).total() == Decimal("0")


def test_lignes_sont_immuables() -> None:
    ligne = _ligne("Abattement", "100000", operation="abattement")
    preuve = Preuve(lignes=(ligne,))
    assert isinstance(preuve.lignes, tuple)
