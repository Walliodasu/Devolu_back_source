"""Écriture française des nombres et des articles dans les textes de calcul (`domain.libelles`)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from devolu.domain.libelles import article_lisible, euros, pourcentage

_FINE = chr(0x202F)


@pytest.mark.parametrize(
    ("montant", "attendu"),
    [
        (Decimal("0"), "0"),
        (Decimal("8072"), f"8{_FINE}072"),
        (Decimal("800000.00"), f"800{_FINE}000"),
        (Decimal("403.6"), "403,60"),
        (Decimal("31388.70"), f"31{_FINE}388,70"),
        (Decimal("87500.125"), f"87{_FINE}500,125"),
        (Decimal("-1594"), f"-1{_FINE}594"),
        (Decimal("-0"), "0"),
    ],
)
def test_euros(montant: Decimal, attendu: str) -> None:
    assert euros(montant) == attendu


def test_pourcentage() -> None:
    assert pourcentage(Decimal("0.05")) == "5"
    assert pourcentage(Decimal("0.3125")) == "31,25"


@pytest.mark.parametrize(
    ("article", "attendu"),
    [
        ("CGI-779", "CGI art. 779"),
        ("CGI-796-0-bis", "CGI art. 796-0 bis"),
        ("CGI-990-I", "CGI art. 990 I"),
        ("CGI-757-B", "CGI art. 757 B"),
        ("CCIV-1401", "C. civ. art. 1401"),
        ("C. civ. art. 757", "C. civ. art. 757"),
        ("CGI art. 669", "CGI art. 669"),
    ],
)
def test_article_lisible(article: str, attendu: str) -> None:
    assert article_lisible(article) == attendu
