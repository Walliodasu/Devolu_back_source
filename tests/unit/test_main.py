"""`/healthz` et `/readyz` — cf. .claude/TODO.md, L0, critère de sortie.

`/healthz` ne doit dépendre d'aucun service externe. `/readyz` doit rester honnête sur ce qui est
effectivement branché à ce stade du projet (Neo4j et le référentiel arrivent en P3/P5).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from devolu.main import create_app
from devolu.settings import Settings


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_healthz_repond_sans_dependance(settings_test: Settings) -> None:
    reponse = _client(settings_test).get("/healthz")

    assert reponse.status_code == 200
    assert reponse.json()["statut"] == "ok"


def test_readyz_annonce_neo4j_et_referentiel_comme_non_prets(settings_test: Settings) -> None:
    """Neo4j et le référentiel n'existent pas avant P3/P5 (voir ADR-002) : /readyz doit le dire."""
    reponse = _client(settings_test).get("/readyz")

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["composants"]["neo4j"] == "non_configure"
    assert corps["composants"]["referentiel"] == "non_charge"
    assert corps["millesime_referentiel"] == settings_test.millesime_referentiel


def test_readyz_signale_redis_indisponible_sans_planter(settings_test: Settings) -> None:
    """Redis n'est pas forcément démarré pendant les tests unitaires : /readyz doit rester honnête,
    jamais lever une exception non gérée pour autant."""
    reponse = _client(settings_test).get("/readyz")

    assert reponse.status_code == 200
    assert reponse.json()["composants"]["redis"] in {"ok", "indisponible"}
