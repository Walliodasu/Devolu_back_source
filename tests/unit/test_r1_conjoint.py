"""R1 — droits du conjoint survivant (C. civ. art. 757, décision D7).

Le plan visait à l'origine le cas 11 (famille recomposée : enfants communs + enfant d'un premier
lit) pour montrer que la présence d'un seul enfant non commun fait disparaître l'option — mais ce
cas est hors périmètre du POC (voir `.claude/TODO.md`, §0 ter). Ce fichier construit l'équivalent
directement sur `FamilyGraph`, sans passer par un fichier du jeu de référence.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import FamilyGraph, LienConjoint, LienEnfant, Personne
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from tests.helpers_golden import ajouter_pacs, charger_cas, construire_family_graph

AS_OF = date(2026, 9, 15)


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def _graphe_enfants_communs() -> FamilyGraph:
    return FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "claire": Personne(ref="claire", vivant=True),
            "alice": Personne(ref="alice", vivant=True),
            "bruno": Personne(ref="bruno", vivant=True),
        },
        liens_enfant=(
            LienEnfant(enfant="alice", parent="paul"),
            LienEnfant(enfant="alice", parent="claire"),
            LienEnfant(enfant="bruno", parent="paul"),
            LienEnfant(enfant="bruno", parent="claire"),
        ),
        liens_conjoint=(
            LienConjoint(epoux_a="paul", epoux_b="claire", regime="communaute_reduite_acquets"),
        ),
    )


def _graphe_un_enfant_non_commun() -> FamilyGraph:
    """Identique, sauf que Bruno n'est l'enfant que de Paul (premier lit) — un seul changement,
    exactement comme le cas 11 du CDC le formule."""
    return FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "claire": Personne(ref="claire", vivant=True),
            "alice": Personne(ref="alice", vivant=True),
            "bruno": Personne(ref="bruno", vivant=True),
        },
        liens_enfant=(
            LienEnfant(enfant="alice", parent="paul"),
            LienEnfant(enfant="alice", parent="claire"),
            LienEnfant(enfant="bruno", parent="paul"),  # pas de lien vers Claire
        ),
        liens_conjoint=(
            LienConjoint(epoux_a="paul", epoux_b="claire", regime="communaute_reduite_acquets"),
        ),
    )


def test_cas_01_option_quart_pp_via_golden(referentiel: ReferentielSnapshot) -> None:
    cas = charger_cas("01-socle")
    g = construire_family_graph(cas.entree)
    devolution = resoudre_devolution(g, "paul", AS_OF, "quart_pp", referentiel)

    assert len(devolution.variantes) == 1
    parts = {h.ref: h.quote_part for h in devolution.variantes[0].heritiers}
    assert parts == {"claire": Fraction(1, 4), "alice": Fraction(3, 8), "bruno": Fraction(3, 8)}


def test_enfants_tous_communs_option_usufruit_total(referentiel: ReferentielSnapshot) -> None:
    g = _graphe_enfants_communs()
    devolution = resoudre_devolution(g, "paul", AS_OF, "usufruit_total", referentiel)

    assert len(devolution.variantes) == 1
    variante = devolution.variantes[0]
    par_ref = {h.ref: h for h in variante.heritiers}

    assert par_ref["claire"].demembrement == "usufruit_total"
    assert par_ref["claire"].quote_part == Fraction(1)
    assert par_ref["alice"].demembrement == "nue_propriete"
    assert par_ref["bruno"].demembrement == "nue_propriete"
    # Les héritiers en nue-propriété partitionnent 100 % du capital entre eux (le conjoint ne
    # prend aucune part du capital sous cette variante, seulement l'usufruit).
    assert par_ref["alice"].quote_part + par_ref["bruno"].quote_part == Fraction(1)


def test_enfants_tous_communs_option_non_exercee_retourne_les_deux_variantes(
    referentiel: ReferentielSnapshot,
) -> None:
    """Décision D7 : si l'option existe mais que le cas ne dit pas laquelle est exercée, R1 ne
    devine pas — il retourne les deux branches chiffrées."""
    g = _graphe_enfants_communs()
    devolution = resoudre_devolution(g, "paul", AS_OF, "non_exercee", referentiel)

    assert {v.libelle for v in devolution.variantes} == {"quart_pp", "usufruit_total"}
    assert len(devolution.variantes) == 2


def test_un_seul_enfant_non_commun_supprime_loption(referentiel: ReferentielSnapshot) -> None:
    """Le seul changement par rapport à `_graphe_enfants_communs` est que Bruno n'est pas issu des
    deux époux : l'option disparaît, même si on la demande explicitement."""
    g = _graphe_un_enfant_non_commun()

    for option_demandee in ("usufruit_total", "non_exercee", "quart_pp"):
        devolution = resoudre_devolution(g, "paul", AS_OF, option_demandee, referentiel)  # type: ignore[arg-type]
        assert len(devolution.variantes) == 1
        assert devolution.variantes[0].libelle == "quart_pp"
        conjoint = next(h for h in devolution.variantes[0].heritiers if h.ref == "claire")
        assert conjoint.quote_part == Fraction(1, 4)
        assert conjoint.demembrement == "aucun"


def test_conjoint_predecede_naucune_part(referentiel: ReferentielSnapshot) -> None:
    g = FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "claire": Personne(ref="claire", vivant=False),  # prédécédée
            "alice": Personne(ref="alice", vivant=True),
        },
        liens_enfant=(LienEnfant(enfant="alice", parent="paul"),),
        liens_conjoint=(
            LienConjoint(epoux_a="paul", epoux_b="claire", regime="communaute_reduite_acquets"),
        ),
    )
    devolution = resoudre_devolution(g, "paul", AS_OF, "quart_pp", referentiel)

    assert len(devolution.variantes) == 1
    parts = {h.ref: h.quote_part for h in devolution.variantes[0].heritiers}
    assert parts == {"alice": Fraction(1)}


def test_partenaire_pacs_nest_jamais_heritier(referentiel: ReferentielSnapshot) -> None:
    """Piège classique explicitement testé (voir `.claude/TODO.md`, L4) : le partenaire de PACS
    est exonéré fiscalement (CGI art. 796-0 bis) mais n'est pas héritier ab intestat."""
    g = FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "jules": Personne(ref="jules", vivant=True),
            "alice": Personne(ref="alice", vivant=True),
        },
        liens_enfant=(LienEnfant(enfant="alice", parent="paul"),),
    )
    g = ajouter_pacs(g, "paul", "jules")

    devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)

    refs = {h.ref for h in devolution.variantes[0].heritiers}
    assert "jules" not in refs
    assert refs == {"alice"}
    assert any("jules" in c and "PACS" in c for c in devolution.configurations_non_gerees)

    # Symétrique, consultée depuis l'autre partenaire (couvre les deux branches de recherche).
    assert g.partenaire_pacs_de("paul") == "jules"
    assert g.partenaire_pacs_de("jules") == "paul"
    assert g.partenaire_pacs_de("alice") is None
