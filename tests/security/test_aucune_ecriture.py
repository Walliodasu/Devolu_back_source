"""Preuve que « le serveur ne stocke rien » (CLAUDE.md) tient aussi côté Neo4j : après une
simulation complète via l'API, `MATCH (n) RETURN count(n)` est **inchangé**. Le graphe familial
d'un cas passe entièrement par `domain.case.models.FamilyGraph`, en mémoire Python (décision D1) —
il n'existe strictement aucun chemin de code qui l'écrirait dans Neo4j.

Nécessite un Neo4j réellement démarré (`poe up`) : marqué `integration`, exclu de `poe test`/
`poe check` (voir `pyproject.toml`, `addopts`), exécuté via `poe test-integration`.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable

from devolu.main import create_app
from devolu.settings import Settings

pytestmark = pytest.mark.integration

_URI = "bolt://localhost:7687"
_AUTH = ("neo4j", "devolu-dev-only")


@pytest.fixture(scope="module")
def client() -> TestClient:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    return TestClient(create_app(settings))


def _compter_noeuds() -> int:
    driver = GraphDatabase.driver(_URI, auth=_AUTH)
    try:
        driver.verify_connectivity()
    except ServiceUnavailable:
        driver.close()
        pytest.skip("Neo4j indisponible sur bolt://localhost:7687 — `poe up` avant ce test.")
    try:
        with driver.session() as session:
            resultat = session.run("MATCH (n) RETURN count(n) AS n").single()
        return int(resultat["n"])
    finally:
        driver.close()


_ENTREE_COMPLETE: dict[str, object] = {
    "defunt": "paul",
    "as_of": "2026-09-15",
    "famille": {
        "personnes": [
            {"ref": "paul", "vivant": False},
            {"ref": "claire", "vivant": True},
            {"ref": "alice", "vivant": True},
        ],
        "liens_enfant": [
            {"enfant": "alice", "parent": "paul"},
            {"enfant": "alice", "parent": "claire"},
        ],
        "liens_conjoint": [
            {"epoux_a": "paul", "epoux_b": "claire", "regime": "communaute_reduite_acquets"}
        ],
    },
    "biens": [
        {
            "ref": "bien1",
            "proprietaire": "paul",
            "valeur_pleine_propriete": "500000",
            "propre_ou_commun": "commun",
        }
    ],
    "option_conjoint": "quart_pp",
}


def test_une_simulation_complete_necrit_rien_dans_neo4j(client: TestClient) -> None:
    avant = _compter_noeuds()

    reponse = client.post("/v1/simulation", json=_ENTREE_COMPLETE)
    assert reponse.status_code == 200

    apres = _compter_noeuds()
    assert apres == avant, (
        f"le nombre de nœuds Neo4j a changé après une simulation : {avant} -> {apres} — "
        "une simulation ne doit jamais écrire dans le référentiel"
    )


def test_plusieurs_simulations_successives_necrivent_toujours_rien(client: TestClient) -> None:
    avant = _compter_noeuds()

    for _ in range(5):
        reponse = client.post("/v1/simulation", json=_ENTREE_COMPLETE)
        assert reponse.status_code == 200

    apres = _compter_noeuds()
    assert apres == avant
