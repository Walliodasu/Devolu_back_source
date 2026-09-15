"""`/healthz` et `/readyz` — cf. .claude/TODO.md, L0, critère de sortie.

`/healthz` ne doit dépendre d'aucun service externe. `/readyz` doit rester honnête sur ce qui est
effectivement branché à ce stade du projet — le référentiel est vérifié pour de vrai depuis la
phase P5 ; Neo4j reste `non_configure` jusqu'à la seconde moitié de P5 (adaptateur Neo4j, D2/Q4).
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


def test_readyz_annonce_neo4j_non_configure_et_referentiel_charge(
    settings_test: Settings,
) -> None:
    """Neo4j n'existe pas avant la seconde moitié de P5 (voir ADR-002) : /readyz doit le dire.
    Le référentiel, lui, est réellement chargé et interrogé depuis P5 (voir `api.deps`)."""
    reponse = _client(settings_test).get("/readyz")

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["composants"]["neo4j"] == "non_configure"
    assert corps["composants"]["referentiel"] == "ok"
    assert corps["millesime_referentiel"] == settings_test.millesime_referentiel


def test_readyz_signale_redis_indisponible_sans_planter(settings_test: Settings) -> None:
    """Redis n'est pas forcément démarré pendant les tests unitaires : /readyz doit rester honnête,
    jamais lever une exception non gérée pour autant."""
    reponse = _client(settings_test).get("/readyz")

    assert reponse.status_code == 200
    assert reponse.json()["composants"]["redis"] in {"ok", "indisponible"}


def test_readyz_signale_neo4j_indisponible_sans_planter() -> None:
    """Neo4j configuré (`DEVOLU_NEO4J_URI` renseigné) mais injoignable — un port qui n'écoute pas,
    sans dépendre d'un conteneur réel — doit rester un `/readyz` 200 dégradé, jamais un 500."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        millesime_referentiel="2026-09-15",
        neo4j_uri="bolt://localhost:1",
        neo4j_user="neo4j",
        neo4j_password="peu-importe",  # type: ignore[arg-type]
    )

    reponse = _client(settings).get("/readyz")

    assert reponse.status_code == 200
    assert reponse.json()["composants"]["neo4j"] == "indisponible"
    # Neo4j n'est pas sur le chemin de calcul (D2) : son indisponibilité ne dégrade jamais `pret`
    # à elle seule — seuls redis et le référentiel comptent (voir `main.py`, docstring de `readyz`).
    assert reponse.json()["statut"] in {"ok", "degrade"}


def test_readyz_survit_a_une_dsn_redis_malformee() -> None:
    """`Redis.from_url()` lève un `ValueError` — pas un `redis.RedisError` — sur une DSN dont le
    schéma est invalide, avant même toute tentative réseau. Régression trouvée par la vérification
    indépendante de la phase P0 : sans ce cas, `/readyz` plantait en 500 au lieu de répondre
    proprement "indisponible"."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        millesime_referentiel="2026-09-15",
        redis_dsn="ceci-nest-pas-une-dsn-valide",
    )

    reponse = _client(settings).get("/readyz")

    assert reponse.status_code == 200
    assert reponse.json()["composants"]["redis"] == "indisponible"
