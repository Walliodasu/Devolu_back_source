"""Valeurs et invariants du domaine (`domain.values`)."""

from __future__ import annotations

from datetime import date, datetime
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from devolu.domain.errors import RepartitionIncoherente
from devolu.domain.values import Bitemporel, Periode, RepartitionQuotesParts, age_revolu

# ---------------------------------------------------------------------------
# RepartitionQuotesParts (décision D4, ADR-004)
# ---------------------------------------------------------------------------


def test_repartition_valide_ne_leve_rien() -> None:
    r = RepartitionQuotesParts(
        parts={
            "alice": Fraction(1, 3),
            "chloe": Fraction(1, 3),
            "lea": Fraction(1, 6),
            "tom": Fraction(1, 6),
        }
    )
    assert r["alice"] == Fraction(1, 3)
    assert r.refs() == {"alice", "chloe", "lea", "tom"}
    assert len(r) == 4
    assert set(iter(r)) == {"alice", "chloe", "lea", "tom"}
    assert dict(r.items()) == r.parts


def test_repartition_incoherente_leve_immediatement() -> None:
    with pytest.raises(RepartitionIncoherente):
        RepartitionQuotesParts(parts={"alice": Fraction(1, 2), "bruno": Fraction(1, 3)})


def test_repartition_est_immuable() -> None:
    parts_source = {"alice": Fraction(1, 1)}
    r = RepartitionQuotesParts(parts=parts_source)
    parts_source["bruno"] = Fraction(0)  # mutation de la source APRÈS construction
    assert r.refs() == {"alice"}, "la répartition ne doit pas voir une mutation de la source"
    with pytest.raises(TypeError):
        r.parts["alice"] = Fraction(0)  # type: ignore[index]


@given(
    n_souches=st.integers(min_value=1, max_value=6),
    n_representants_par_souche=st.lists(
        st.integers(min_value=1, max_value=5), min_size=1, max_size=6
    ),
)
def test_partition_en_souches_puis_par_tete_somme_exactement_un(
    n_souches: int, n_representants_par_souche: list[int]
) -> None:
    """Reproduit l'invariant central du CDC §2.9 : une succession divisée en N souches, chacune
    ensuite divisée par tête entre ses représentants, doit sommer exactement à 1 — y compris
    quand N ne divise pas 1 de façon décimale exacte (ex. 3 souches -> 1/3 chacune)."""
    tailles = n_representants_par_souche[:n_souches] or [1]
    while len(tailles) < n_souches:
        tailles.append(1)

    parts: dict[str, Fraction] = {}
    for i, taille in enumerate(tailles):
        part_souche = Fraction(1, n_souches)
        part_par_tete = part_souche / taille
        for j in range(taille):
            parts[f"souche{i}_membre{j}"] = part_par_tete

    r = RepartitionQuotesParts(parts=parts)  # ne doit pas lever
    assert sum(r.parts.values(), start=Fraction(0)) == Fraction(1)


# ---------------------------------------------------------------------------
# Periode
# ---------------------------------------------------------------------------


def test_periode_contient() -> None:
    p = Periode(debut=date(2020, 1, 1), fin=date(2021, 1, 1))
    assert p.contient(date(2020, 1, 1))  # borne inférieure incluse
    assert not p.contient(date(2021, 1, 1))  # borne supérieure exclue
    assert p.contient(date(2020, 6, 15))
    assert not p.contient(date(2019, 12, 31))


def test_periode_ouverte_ne_finit_jamais() -> None:
    p = Periode(debut=date(2020, 1, 1), fin=None)
    assert p.contient(date(2099, 1, 1))


def test_periode_bornes_incoherentes_leve() -> None:
    with pytest.raises(ValueError, match="incohérente"):
        Periode(debut=date(2020, 1, 1), fin=date(2019, 1, 1))


def test_periode_chevauche_et_intersection() -> None:
    a = Periode(debut=date(2020, 1, 1), fin=date(2021, 1, 1))
    b = Periode(debut=date(2020, 6, 1), fin=date(2022, 1, 1))
    c = Periode(debut=date(2021, 1, 1), fin=date(2022, 1, 1))  # adjacente à `a`, ne chevauche pas

    assert a.chevauche(b)
    assert a.intersection(b) == Periode(debut=date(2020, 6, 1), fin=date(2021, 1, 1))
    assert not a.chevauche(c)
    assert a.intersection(c) is None


# ---------------------------------------------------------------------------
# Bitemporel (décision D9)
# ---------------------------------------------------------------------------


def test_bitemporel_visible_selon_as_of() -> None:
    b = Bitemporel(valid_from=date(2026, 1, 1), valid_to=None, recorded_at=datetime(2025, 12, 1))
    assert not b.visible_a(date(2025, 12, 31))
    assert b.visible_a(date(2026, 1, 1))


def test_bitemporel_nest_plus_visible_apres_valid_to() -> None:
    """Une règle qui a cessé de s'appliquer (ex. un barème remplacé par une réforme) ne doit
    plus être visible à une date postérieure à `valid_to` — même si elle l'a bien été avant."""
    b = Bitemporel(
        valid_from=date(2020, 1, 1), valid_to=date(2026, 1, 1), recorded_at=datetime(2019, 6, 1)
    )
    assert b.visible_a(date(2025, 12, 31))
    assert not b.visible_a(date(2026, 1, 1))


def test_bitemporel_visible_selon_known_as_of() -> None:
    """Un abattement modifié le 2026-06-01 (recorded_at) ne doit pas apparaître dans une
    simulation rejouée en connaissance d'avant cette date (D9 : rejouer hier à l'identique)."""
    b = Bitemporel(
        valid_from=date(2026, 1, 1), valid_to=None, recorded_at=datetime(2026, 6, 1, 12, 0)
    )
    assert not b.visible_a(date(2026, 9, 15), known_as_of=datetime(2026, 3, 1))
    assert b.visible_a(date(2026, 9, 15), known_as_of=datetime(2026, 7, 1))
    assert b.visible_a(date(2026, 9, 15))  # sans known_as_of : seul l'axe légal compte


# ---------------------------------------------------------------------------
# age_revolu (ADR-014)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("naissance", "reference", "attendu"),
    [
        (date(1959, 9, 15), date(2026, 9, 14), 66),  # veille du 67e anniversaire
        (date(1959, 9, 15), date(2026, 9, 15), 67),  # jour même : révolu dès aujourd'hui
        (date(1959, 9, 15), date(2026, 9, 16), 67),  # lendemain
        # Née un 29 février : en année non bissextile, l'anniversaire est réputé le 28 (voir
        # `age_revolu`) — c'est donc ce jour-là, et pas le lendemain, que l'âge devient révolu.
        (date(2000, 2, 29), date(2025, 2, 27), 24),  # veille du 28 réputé anniversaire
        (date(2000, 2, 29), date(2025, 2, 28), 25),  # jour réputé de l'anniversaire
        (date(2000, 2, 29), date(2025, 3, 1), 25),  # lendemain : âge inchangé
    ],
)
def test_age_revolu_aux_bornes(naissance: date, reference: date, attendu: int) -> None:
    assert age_revolu(naissance, reference) == attendu


def test_age_revolu_refuse_une_reference_avant_la_naissance() -> None:
    with pytest.raises(ValueError, match="antérieure"):
        age_revolu(date(2020, 1, 1), date(2019, 1, 1))


@given(
    annees=st.integers(min_value=0, max_value=100),
    jours_supplementaires=st.integers(min_value=0, max_value=364),
)
def test_age_revolu_stable_tout_au_long_de_lannee_de_naissance(
    annees: int, jours_supplementaires: int
) -> None:
    """Né un 1er janvier : n'importe quel jour de l'année `1990 + annees` (jusqu'à 364 jours
    plus tard, donc sans jamais atteindre le 1er janvier suivant) donne le même âge révolu,
    exactement `annees`."""
    from datetime import timedelta

    naissance = date(1990, 1, 1)
    reference = date(1990 + annees, 1, 1) + timedelta(days=jours_supplementaires)
    assert age_revolu(naissance, reference) == annees
