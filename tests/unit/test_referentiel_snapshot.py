"""`ReferentielSnapshot` — l'implémentation de référence du port `ReferentielReader` (décision D2).

Critère de sortie de la phase P3 (`.claude/TODO.md`, L3) : une requête retourne le barème de
l'usufruit pour un usufruitier de 67 ans, avec sa citation — voir `test_bareme_usufruit.py` pour
ce cas précis. Ce fichier couvre le reste de la surface du port.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.errors import ReferentielIncomplet

AS_OF = date(2026, 9, 15)


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def test_millesime(referentiel: ReferentielSnapshot) -> None:
    assert referentiel.millesime() == "2026-09-15"


def test_abattement_ligne_directe(referentiel: ReferentielSnapshot) -> None:
    a = referentiel.abattement("enfant", AS_OF)
    assert a is not None
    assert a.montant == Decimal("100000")
    assert a.renouvelable_ans == 15
    assert a.portee == "par_beneficiaire"
    assert a.article_code == "CGI-779"


def test_abattement_handicap_cumulable(referentiel: ReferentielSnapshot) -> None:
    handicap = referentiel.abattement("handicap", AS_OF)
    ligne_directe = referentiel.abattement("enfant", AS_OF)
    assert handicap is not None
    assert handicap.montant == Decimal("159325")
    assert ligne_directe is not None
    assert ligne_directe.code in handicap.cumulable_avec


def test_abattement_assurance_vie_990i_par_beneficiaire(referentiel: ReferentielSnapshot) -> None:
    a = referentiel.abattement("assurance_vie_990i", AS_OF)
    assert a is not None
    assert a.montant == Decimal("152500")
    assert a.portee == "par_beneficiaire"
    assert a.renouvelable_ans is None  # hors mécanisme de rappel fiscal (décision D6)


def test_abattement_assurance_vie_757b_global(referentiel: ReferentielSnapshot) -> None:
    a = referentiel.abattement("assurance_vie_757b", AS_OF)
    assert a is not None
    assert a.montant == Decimal("30500")
    assert a.portee == "global"


def test_abattement_inconnu_retourne_none(referentiel: ReferentielSnapshot) -> None:
    assert referentiel.abattement("lien-qui-nexiste-pas", AS_OF) is None


def test_bareme_ligne_directe_sept_tranches(referentiel: ReferentielSnapshot) -> None:
    b = referentiel.bareme("enfant", AS_OF)
    assert len(b.tranches) == 7
    assert b.tranches[0].taux == Decimal("0.05")
    assert b.tranches[-1].taux == Decimal("0.45")
    assert b.tranches[-1].borne_sup is None


def test_bareme_non_parents_taux_unique_60_pourcent(referentiel: ReferentielSnapshot) -> None:
    b = referentiel.bareme("autre", AS_OF)
    assert len(b.tranches) == 1
    assert b.tranches[0].taux == Decimal("0.60")
    assert b.tranches[0].borne_inf == Decimal("0")


def test_bareme_inconnu_leve_referentiel_incomplet(referentiel: ReferentielSnapshot) -> None:
    with pytest.raises(ReferentielIncomplet):
        referentiel.bareme("lien-qui-nexiste-pas", AS_OF)


@pytest.mark.parametrize(
    ("nb_enfants", "reserve_attendue"),
    [(1, Fraction(1, 2)), (2, Fraction(2, 3)), (3, Fraction(3, 4)), (4, Fraction(3, 4))],
)
def test_reserve_selon_nombre_enfants(
    referentiel: ReferentielSnapshot, nb_enfants: int, reserve_attendue: Fraction
) -> None:
    assert referentiel.reserve(nb_enfants, AS_OF) == reserve_attendue


def test_bareme_reserve_expose_son_article(referentiel: ReferentielSnapshot) -> None:
    """Régression trouvée par la vérification indépendante de la phase P3 : le port n'exposait
    aucun moyen de citer l'art. 913 en même temps que la fraction de réserve."""
    b = referentiel.bareme_reserve(AS_OF)
    assert b.article_code == "CCIV-913"
    citations = referentiel.citations([b.article_code])
    assert len(citations) == 1


def test_reserve_refuse_zero_enfant(referentiel: ReferentielSnapshot) -> None:
    with pytest.raises(ValueError, match="au moins un enfant"):
        referentiel.reserve(0, AS_OF)


def test_regime_communaute_et_separation(referentiel: ReferentielSnapshot) -> None:
    communaute = referentiel.regime("communaute_reduite_acquets", AS_OF)
    separation = referentiel.regime("separation_de_biens", AS_OF)
    assert communaute.quote_part_commune == Fraction(1, 2)
    assert separation.quote_part_commune == Fraction(0)


def test_regime_inconnu_leve_referentiel_incomplet(referentiel: ReferentielSnapshot) -> None:
    with pytest.raises(ReferentielIncomplet):
        referentiel.regime("regime-qui-nexiste-pas", AS_OF)


# Une date antérieure à `valid_from` de toutes les entrées du référentiel : les trois méthodes
# suivantes doivent lever `ReferentielIncomplet` plutôt que de retourner une valeur par défaut
# silencieuse — un `KeyError` nu jusqu'à la phase P5 (voir `.claude/TODO.md`, L6/6b : trouvé par
# la vérification indépendante d'une route publique qui laissait fuiter un 500 au lieu d'un 404
# propre sur une date hors plage, une entrée client prévisible).
_AVANT_TOUT_LE_REFERENTIEL = date(1900, 1, 1)


def test_bareme_usufruit_non_visible_leve_referentiel_incomplet(
    referentiel: ReferentielSnapshot,
) -> None:
    with pytest.raises(ReferentielIncomplet):
        referentiel.bareme_usufruit(_AVANT_TOUT_LE_REFERENTIEL)


def test_reserve_non_visible_leve_referentiel_incomplet(referentiel: ReferentielSnapshot) -> None:
    with pytest.raises(ReferentielIncomplet):
        referentiel.reserve(1, _AVANT_TOUT_LE_REFERENTIEL)


def test_regle_arrondi_non_visible_leve_referentiel_incomplet(
    referentiel: ReferentielSnapshot,
) -> None:
    with pytest.raises(ReferentielIncomplet):
        referentiel.regle_arrondi("droits_succession", _AVANT_TOUT_LE_REFERENTIEL)


def test_exoneration_conjoint_et_partenaire_pacs(referentiel: ReferentielSnapshot) -> None:
    assert referentiel.exoneration("conjoint", AS_OF) is not None
    assert referentiel.exoneration("partenaire_pacs", AS_OF) is not None
    assert referentiel.exoneration("enfant", AS_OF) is None


def test_aucune_condition_chargee_au_millesime_actuel(referentiel: ReferentielSnapshot) -> None:
    """Voir ADR-015 : le référentiel ne charge aucune Condition tant qu'aucune n'est vérifiée."""
    assert referentiel.conditions("abattement_residuel", AS_OF) == []


def test_regle_arrondi(referentiel: ReferentielSnapshot) -> None:
    r = referentiel.regle_arrondi("droits_succession", AS_OF)
    assert r.unite == Decimal("0.01")
    assert r.mode == "half_up"
    assert (
        r.article_code is None
    )  # non vérifié contre un article dédié, voir referentiel/arrondis.yaml


def test_citations_ignore_les_codes_inconnus(referentiel: ReferentielSnapshot) -> None:
    citations = referentiel.citations(["CGI-777", "code-qui-nexiste-pas", "CGI-669"])
    assert {c.article_code for c in citations} == {"CGI-777", "CGI-669"}


def test_toutes_les_citations_pointent_vers_legifrance(referentiel: ReferentielSnapshot) -> None:
    tous_les_codes = [
        "CGI-669",
        "CGI-777",
        "CGI-779",
        "CGI-784",
        "CGI-788",
        "CGI-796-0-bis",
        "CGI-990-I",
        "CGI-757-B",
        "CCIV-734",
        "CCIV-751",
        "CCIV-752",
        "CCIV-753",
        "CCIV-757",
        "CCIV-913",
        "CCIV-922",
        "CCIV-1401",
        "CCIV-1536",
    ]
    citations = referentiel.citations(tous_les_codes)
    assert len(citations) == len(tous_les_codes)
    for citation in citations:
        assert citation.url.startswith("https://www.legifrance.gouv.fr/")
        assert citation.extrait
