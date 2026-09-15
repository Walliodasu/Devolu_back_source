"""R1 — représentation successorale, sur les cas 03 (une souche) et 04 (deux niveaux, le cas de
démonstration du CDC) du jeu de référence.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from tests.helpers_golden import charger_cas, construire_family_graph

AS_OF = date(2026, 9, 15)


def _referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def test_cas_03_une_souche_representee() -> None:
    cas = charger_cas("03-representation-une-souche")
    g = construire_family_graph(cas.entree)
    devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", _referentiel())

    assert len(devolution.variantes) == 1
    parts = {h.ref: h.quote_part for h in devolution.variantes[0].heritiers}
    assert parts == {
        "alice": Fraction(1, 3),
        "chloe": Fraction(1, 3),
        "lea": Fraction(1, 6),
        "tom": Fraction(1, 6),
    }

    par_ref = {h.ref: h for h in devolution.variantes[0].heritiers}
    assert par_ref["alice"].represente is False
    assert par_ref["lea"].represente is True
    assert par_ref["lea"].souche == "bruno"
    assert par_ref["lea"].degre == 2
    assert par_ref["tom"].souche == "bruno"


def test_cas_04_representation_a_deux_niveaux() -> None:
    """Le cas de démonstration du CDC : rien dans l'énoncé ne dit a priori qu'il faut descendre
    deux niveaux plutôt qu'un — R1 doit le découvrir par la traversée, pas par une profondeur
    codée en dur."""
    cas = charger_cas("04-representation-deux-niveaux")
    g = construire_family_graph(cas.entree)
    devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", _referentiel())

    parts = {h.ref: h.quote_part for h in devolution.variantes[0].heritiers}
    assert parts == {
        "alice": Fraction(1, 2),
        "nina": Fraction(1, 4),
        "leo": Fraction(1, 4),
    }

    par_ref = {h.ref: h for h in devolution.variantes[0].heritiers}
    assert par_ref["nina"].degre == 3
    assert par_ref["nina"].souche == "bruno"  # la souche reste l'auteur d'origine, pas Tom
    assert par_ref["nina"].represente is True


def test_reserve_et_quotite_disponible_cas_03_trois_souches() -> None:
    """Trois souches (Alice, Chloé, la souche Bruno) : réserve des 3 enfants ou plus = 3/4
    (C. civ. art. 913) — les souches comptent pour une tête chacune (art. 913-1), pas pour leurs
    représentants individuels."""
    cas = charger_cas("03-representation-une-souche")
    g = construire_family_graph(cas.entree)
    devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", _referentiel())

    assert devolution.variantes[0].reserve == Fraction(3, 4)
    assert devolution.variantes[0].quotite_disponible == Fraction(1, 4)


def test_reserve_cas_04_deux_souches_malgre_quatre_representants() -> None:
    """Deux souches (Alice, la souche Bruno) malgré trois représentants en tout (Alice, Nina,
    Léo) : réserve à 2 enfants = 2/3, pas la réserve à 3 têtes."""
    cas = charger_cas("04-representation-deux-niveaux")
    g = construire_family_graph(cas.entree)
    devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", _referentiel())

    assert devolution.variantes[0].reserve == Fraction(2, 3)
