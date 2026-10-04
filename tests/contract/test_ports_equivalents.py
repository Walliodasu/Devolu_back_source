"""`adapters.memory.ReferentielSnapshot` et `adapters.neo4j.Neo4jReferentielSnapshot` implémentent
le même port `ReferentielReader` (décision D2/Q4) : ce fichier prouve qu'elles répondent
**identiquement** sur toute la surface du port, pas seulement qu'elles compilent contre le même
`Protocol`. Les deux délèguent la sélection bitemporelle à la même fonction pure
(`domain.referentiel.bitemporel_select.visible`) — un écart ici trahirait une erreur de lecture ou
de conversion dans l'un des deux adaptateurs, jamais une divergence de règle métier.

Nécessite un Neo4j réellement chargé (`poe up`, `poe load-referentiel`) : marqué `integration`,
exclu de `poe test`/`poe check` (voir `pyproject.toml`, `addopts`), exécuté via
`poe test-integration`.
"""

from __future__ import annotations

from datetime import date

import pytest
from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.adapters.neo4j.snapshot import Neo4jReferentielSnapshot
from devolu.domain.errors import ReferentielIncomplet

pytestmark = pytest.mark.integration

AS_OF = date(2026, 9, 15)

_URI = "bolt://127.0.0.1:7687"
_AUTH = ("neo4j", "devolu-dev-only")


@pytest.fixture(scope="module")
def memoire() -> ReferentielSnapshot:
    return ReferentielSnapshot()


@pytest.fixture(scope="module")
def neo4j() -> Neo4jReferentielSnapshot:
    driver = GraphDatabase.driver(_URI, auth=_AUTH)
    try:
        driver.verify_connectivity()
    except ServiceUnavailable:
        driver.close()
        pytest.skip(
            "Neo4j indisponible sur bolt://127.0.0.1:7687 — `poe up` puis "
            "`poe load-referentiel` avant `poe test-integration`."
        )
    adaptateur = Neo4jReferentielSnapshot(driver)
    yield adaptateur
    adaptateur.close()


def test_millesime_identique(memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot) -> None:
    assert neo4j.millesime() == memoire.millesime()


@pytest.mark.parametrize(
    "lien_parente",
    [
        "enfant",
        "conjoint",
        "partenaire_pacs",
        "frere_soeur",
        "neveu_niece",
        "parent_eloigne",
        "autre",
        "handicap",
        "assurance_vie_990i",
        "assurance_vie_757b",
    ],
)
def test_abattement_identique(
    lien_parente: str, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.abattement(lien_parente, AS_OF) == memoire.abattement(lien_parente, AS_OF)


@pytest.mark.parametrize(
    "lien_parente",
    ["enfant", "frere_soeur", "parent_eloigne", "autre", "neveu_niece", "assurance_vie_990i"],
)
def test_bareme_identique(
    lien_parente: str, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.bareme(lien_parente, AS_OF) == memoire.bareme(lien_parente, AS_OF)


def test_bareme_usufruit_identique(
    memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.bareme_usufruit(AS_OF) == memoire.bareme_usufruit(AS_OF)


@pytest.mark.parametrize("age", [0, 10, 21, 45, 67, 91, 105])
def test_quotite_usufruit_identique(
    age: int, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.quotite_usufruit(age, AS_OF) == memoire.quotite_usufruit(age, AS_OF)


def test_bareme_reserve_identique(
    memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.bareme_reserve(AS_OF) == memoire.bareme_reserve(AS_OF)


@pytest.mark.parametrize("nb_enfants", [1, 2, 3, 4])
def test_reserve_identique(
    nb_enfants: int, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.reserve(nb_enfants, AS_OF) == memoire.reserve(nb_enfants, AS_OF)


@pytest.mark.parametrize("code", ["communaute_reduite_acquets", "separation_de_biens"])
def test_regime_identique(
    code: str, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.regime(code, AS_OF) == memoire.regime(code, AS_OF)


@pytest.mark.parametrize("lien_parente", ["conjoint", "partenaire_pacs", "enfant"])
def test_exoneration_identique(
    lien_parente: str, memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.exoneration(lien_parente, AS_OF) == memoire.exoneration(lien_parente, AS_OF)


def test_regle_arrondi_identique(
    memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    assert neo4j.regle_arrondi("droits_succession", AS_OF) == memoire.regle_arrondi(
        "droits_succession", AS_OF
    )


def test_citations_identiques_et_dans_le_meme_ordre(
    memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    codes = ["CGI-784", "CODE-INEXISTANT", "CCIV-922", "CGI-777"]
    assert neo4j.citations(codes) == memoire.citations(codes)


def test_date_hors_plage_leve_la_meme_erreur_sur_les_deux_adaptateurs(
    memoire: ReferentielSnapshot, neo4j: Neo4jReferentielSnapshot
) -> None:
    avant_tout = date(1900, 1, 1)
    with pytest.raises(ReferentielIncomplet):
        memoire.bareme_usufruit(avant_tout)
    with pytest.raises(ReferentielIncomplet):
        neo4j.bareme_usufruit(avant_tout)
