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


# Espace fine insécable, séparateur de milliers des libellés (`domain.libelles`).
_FINE = chr(0x202F)

_LIGNE_PART = LigneCalcul(
    libelle="Part brute de alice",
    montant=Decimal("250000"),
    operation="constat",
    article="C. civ. art. 734",
    article_version=date(2026, 9, 15),
    detail=f"500{_FINE}000 € x 1/2",
)
_LIGNE_TRANCHE = LigneCalcul(
    libelle=f"Tranche de 15{_FINE}932 à 552{_FINE}324 € à 20 %",
    montant=Decimal("6813.60"),
    operation="tranche",
    article="CGI art. 777",
    article_version=date(2026, 9, 15),
    detail=f"34{_FINE}068 € taxés à 20 %",
)


def test_un_numero_d_article_cite_ne_fait_pas_supprimer_la_phrase() -> None:
    """Régression : « art. 734 » était lu comme un montant inconnu, et la phrase disparaissait —
    presque tout le rapport avec elle, puisque chaque phrase sourcée cite son article."""
    brouillon = "Alice reçoit une part brute de 250 000 € (C. civ. art. 734)."

    assert citer(brouillon, [_LIGNE_PART]) == brouillon


def test_les_abreviations_d_une_citation_ne_coupent_pas_la_phrase() -> None:
    brouillon = "Selon le C. civ. art. 734, Alice reçoit 250 000 €. Fin."

    assert citer(brouillon, [_LIGNE_PART]) == brouillon


def test_un_taux_ou_une_borne_de_tranche_ecrits_dans_la_trace_sont_sources() -> None:
    brouillon = "Au-delà de 15 932 €, la part est taxée à 20 %, soit 6 813,60 €."

    assert citer(brouillon, [_LIGNE_TRANCHE]) == brouillon


def test_un_nombre_absent_de_toute_la_trace_reste_supprime() -> None:
    brouillon = "La part est taxée à 45 %. Alice reçoit 250 000 €."

    assert citer(brouillon, [_LIGNE_PART, _LIGNE_TRANCHE]) == "Alice reçoit 250 000 €."


def test_les_paragraphes_sont_conserves() -> None:
    brouillon = "Synthèse sans chiffre.\n\nAlice reçoit 250 000 €."

    assert citer(brouillon, [_LIGNE_PART]) == brouillon
