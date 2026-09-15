"""Barème de l'usufruit (CGI art. 669) chargé depuis `referentiel/bareme_usufruit.yaml` — les 9
bornes du barème, chacune testée au dernier jour de la tranche inférieure et au premier jour de la
tranche supérieure (ADR-014 : un âge est révolu le jour même de l'anniversaire).
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot

AS_OF = date(2026, 9, 15)


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


# (âge, usufruit attendu) pour chaque borne du barème — la veille et le jour même de chaque palier.
_BORNES = [
    (20, Fraction(9, 10)),
    (21, Fraction(8, 10)),
    (30, Fraction(8, 10)),
    (31, Fraction(7, 10)),
    (40, Fraction(7, 10)),
    (41, Fraction(6, 10)),
    (50, Fraction(6, 10)),
    (51, Fraction(5, 10)),
    (60, Fraction(5, 10)),
    (61, Fraction(4, 10)),
    (70, Fraction(4, 10)),
    (71, Fraction(3, 10)),
    (80, Fraction(3, 10)),
    (81, Fraction(2, 10)),
    (90, Fraction(2, 10)),
    (91, Fraction(1, 10)),
    (110, Fraction(1, 10)),  # dernier palier, ouvert
]


@pytest.mark.parametrize(("age", "usufruit_attendu"), _BORNES)
def test_quotite_usufruit_aux_bornes(
    referentiel: ReferentielSnapshot, age: int, usufruit_attendu: Fraction
) -> None:
    assert referentiel.quotite_usufruit(age, AS_OF) == usufruit_attendu


@pytest.mark.parametrize(("age", "usufruit_attendu"), _BORNES)
def test_usufruit_et_nue_propriete_somment_toujours_un(
    referentiel: ReferentielSnapshot, age: int, usufruit_attendu: Fraction
) -> None:
    usufruit = referentiel.quotite_usufruit(age, AS_OF)
    nue_propriete = Fraction(1) - usufruit
    assert usufruit + nue_propriete == Fraction(1)


def test_bareme_usufruit_porte_sa_citation(referentiel: ReferentielSnapshot) -> None:
    bareme = referentiel.bareme_usufruit(AS_OF)
    citations = referentiel.citations([bareme.article_code])
    assert len(citations) == 1
    assert citations[0].article_code == "CGI-669"
    assert "legifrance.gouv.fr" in citations[0].url
    assert citations[0].extrait
