"""Le citateur (`agents/nodes/citator.py`) est déterministe (D8) : une phrase contenant un nombre
absent des `LigneCalcul` est supprimée, jamais laissée passer parce que le reste de la phrase
semble correct."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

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


# --- Sur la trace réelle du cas 01 (Paul, Claire, Alice, Bruno) ------------------------------


def _trace_cas_01() -> tuple[list[LigneCalcul], list[Decimal]]:
    from devolu.adapters.memory.snapshot import ReferentielSnapshot
    from devolu.domain.resolvers.r1_devolution import resoudre_devolution
    from devolu.domain.resolvers.r2_liquidation import liquider
    from devolu.domain.resolvers.r3_fiscalite import calculer_droits
    from tests.helpers_golden import charger_cas, construire_family_graph

    entree = charger_cas("01-socle").entree
    graphe = construire_family_graph(entree)
    ref = ReferentielSnapshot()
    (variante,) = resoudre_devolution(
        graphe, entree.defunt, entree.as_of, "quart_pp", ref
    ).variantes
    liquidation = liquider(graphe, entree.defunt, variante, entree.as_of, ref)
    fiscalite = calculer_droits(graphe, entree.defunt, entree.as_of, ref, variante, liquidation)
    lignes = [*liquidation.lignes, *fiscalite.lignes]
    for droits in fiscalite.par_heritier:
        lignes.extend(droits.lignes)
    synthese = [fiscalite.total, *(d.droits_dus for d in fiscalite.par_heritier)]
    return lignes, synthese


@pytest.mark.parametrize(
    "phrase",
    [
        "Claire est exonérée de droits (CGI art. 796-0 bis).",
        "Claire reçoit 1/4 de la succession, soit 125 000 € (C. civ. art. 757).",
        "Alice et Bruno reçoivent chacun 3/8 de la succession.",
        "Selon le C. civ. art. 734, Alice reçoit 187 500 €.",
        "Au-delà de 15 932 €, la part est taxée à 20 %.",
        "Alice doit 15 694,35 € de droits.",
        "Le total des droits s'élève à 31 388,70 euros.",
    ],
)
def test_phrase_sourcee_conservee(phrase: str) -> None:
    lignes, synthese = _trace_cas_01()
    assert citer(phrase, lignes, synthese) == phrase


@pytest.mark.parametrize(
    "phrase",
    [
        "Bruno paie 734 € de frais.",  # un numéro d'article présenté comme des euros
        "Les droits atteignent 2 000 000 €.",  # ni montant du moteur, ni euros de la trace
        "L'abattement est de 10 €.",
        "Le taux applicable est de 3 %.",  # aucun taux de 3 % dans la trace
        "Alice doit 3.000.000 € de droits.",  # groupement par points lu en entier
        "Claire paie 7 960 €.",  # ancien artefact de fusion « 796-0 » → 7960
        "La part est taxée à 45 %.",
        # Écritures de l'unité qui contournaient la comparaison (contre-vérification) :
        "Bruno paie 734 Euros de frais.",
        "Bruno paie 734 EUR de frais.",
        "Bruno paie EUR 734 de frais.",
        "Bruno paie €734 de frais.",
        "Les droits sont de 15 mille euros.",
        "Les droits atteignent 2 millions d'euros.",
        "Le patrimoine vaut 500 k€.",
        "Le taux est de 3 pour cent.",
        "Le taux est de 3 p. 100.",
        "Le taux est de 3 ‰.",
    ],
)
def test_nombre_non_source_supprime(phrase: str) -> None:
    lignes, synthese = _trace_cas_01()
    assert citer(phrase, lignes, synthese) == ""


def test_les_paragraphes_sont_conserves() -> None:
    lignes, synthese = _trace_cas_01()
    brouillon = "Synthèse sans chiffre.\n\nAlice reçoit 187 500 €."
    assert citer(brouillon, lignes, synthese) == brouillon
