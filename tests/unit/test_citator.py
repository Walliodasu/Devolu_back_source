"""Le citateur (`agents/nodes/citator.py`) est déterministe (D8) : une phrase contenant un nombre
absent des `LigneCalcul` est supprimée, jamais laissée passer parce que le reste de la phrase
semble correct."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from devolu.agents.nodes.citator import citer
from devolu.domain.trace import LigneCalcul

_LIGNE = LigneCalcul(
    libelle="Droits dus",
    montant=Decimal("31388.70"),
    operation="tranche",
    article="CGI art. 777",
    article_version=date(2026, 9, 15),
    detail="",
)


def test_phrase_avec_un_montant_absent_est_supprimee() -> None:
    brouillon = "Les droits dus s'élèvent à 99999.99 euros."

    resultat = citer(brouillon, [_LIGNE])

    assert resultat == ""


def test_phrase_avec_un_montant_present_est_conservee() -> None:
    brouillon = "Les droits dus s'élèvent à 31388.70 euros."

    resultat = citer(brouillon, [_LIGNE])

    assert resultat == brouillon


def test_phrase_sans_chiffre_est_toujours_conservee() -> None:
    brouillon = "Ce résultat est une simulation, non opposable."

    resultat = citer(brouillon, [_LIGNE])

    assert resultat == brouillon


def test_seule_la_phrase_fautive_est_supprimee_les_autres_survivent() -> None:
    brouillon = (
        "Introduction sans chiffre. Les droits dus s'élèvent à 31388.70 euros. "
        "Un montant invente de 12345.00 euros n'existe pas."
    )

    resultat = citer(brouillon, [_LIGNE])

    assert "Introduction sans chiffre." in resultat
    assert "31388.70" in resultat
    assert "12345.00" not in resultat
