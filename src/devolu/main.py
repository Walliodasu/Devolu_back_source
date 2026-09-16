"""Point d'entrée FastAPI.

`create_app()` est la seule façon de construire l'application — jamais d'`app = FastAPI()` au
niveau module ailleurs dans le dépôt. Le serveur se lance en mode « factory » d'uvicorn
(`uvicorn devolu.main:create_app --factory`, voir la tâche `poe serve`) : rien n'est instancié à
l'import du module, ce qui garde le module important sans effet de bord pour les tests.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import neo4j
import redis
import structlog
from fastapi import FastAPI

from devolu.api.deps import get_referentiel
from devolu.api.errors import install_exception_handlers
from devolu.api.routers.conversation import router as conversation_router
from devolu.api.routers.referentiel import router as referentiel_router
from devolu.api.routers.simulation import router as simulation_router
from devolu.observability.logging import configurer_logging
from devolu.settings import Settings, get_settings

logger = structlog.get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application. `settings` est injectable pour les tests ; sinon lu depuis l'env."""
    settings = settings or get_settings()
    configurer_logging(settings.env)

    app = FastAPI(
        title="Dévolu — API de simulation de transmission patrimoniale",
        version="0.1.0",
        description=(
            "Outil de simulation à vocation informative. Résultats non opposables ; "
            "validation par un professionnel (notaire, CGP) nécessaire avant toute décision."
        ),
    )
    app.state.settings = settings
    install_exception_handlers(app)
    app.include_router(simulation_router)
    app.include_router(referentiel_router)
    app.include_router(conversation_router)

    @app.get("/healthz", tags=["infra"])
    async def healthz() -> dict[str, Any]:
        """Vivacité seule : le processus répond. Ne vérifie aucune dépendance externe."""
        return {"statut": "ok", "horodatage": datetime.now(UTC).isoformat()}

    @app.get("/readyz", tags=["infra"])
    async def readyz() -> dict[str, Any]:
        """Disponibilité réelle des dépendances **effectivement branchées à ce stade du projet**.

        Le référentiel (`adapters.memory.ReferentielSnapshot`) est vérifié depuis la phase P5 :
        chargé et interrogé pour de vrai, jamais supposé prêt. Neo4j reste `non_configure` tant
        que `DEVOLU_NEO4J_URI` n'est pas renseigné — il n'est pas sur le chemin de calcul (D2), un
        déploiement peut fonctionner sans, `/readyz` ne doit donc jamais le compter dans `pret`.
        """
        composants: dict[str, str] = {}

        try:
            client = redis.Redis.from_url(settings.redis_dsn, socket_connect_timeout=1)
            client.ping()
            composants["redis"] = "ok"
        except (redis.RedisError, ValueError) as exc:
            # `ValueError` couvre une `DEVOLU_REDIS_DSN` malformée : `Redis.from_url()` la lève
            # avant même la moindre tentative réseau, donc avant que `redis.RedisError` ne
            # puisse s'appliquer. Sans ce second type, une DSN mal écrite ferait planter
            # `/readyz` en 500 au lieu de renvoyer proprement "indisponible" — trouvé par la
            # vérification indépendante de la phase P0.
            composants["redis"] = "indisponible"
            logger.error("readyz_redis_indisponible", type_exception=type(exc).__name__)

        try:
            referentiel = get_referentiel()
            millesime_referentiel = referentiel.millesime()
            composants["referentiel"] = "ok"
        except Exception as exc:  # /readyz doit rester en 200 dégradé, jamais 500
            composants["referentiel"] = "indisponible"
            millesime_referentiel = settings.millesime_referentiel
            logger.error("readyz_referentiel_indisponible", type_exception=type(exc).__name__)

        if settings.neo4j_uri and settings.neo4j_user and settings.neo4j_password:
            try:
                driver = neo4j.GraphDatabase.driver(
                    settings.neo4j_uri,
                    auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
                )
                try:
                    driver.verify_connectivity()
                    composants["neo4j"] = "ok"
                finally:
                    driver.close()
            except neo4j.exceptions.GqlError as exc:
                # Base commune à `DriverError` (ex. `ServiceUnavailable`, connexion impossible)
                # et `Neo4jError` (erreur renvoyée par le serveur) — les deux doivent dégrader
                # `/readyz` proprement, jamais planter en 500.
                composants["neo4j"] = "indisponible"
                logger.error("readyz_neo4j_indisponible", type_exception=type(exc).__name__)
        else:
            composants["neo4j"] = "non_configure"

        pret = composants["redis"] == "ok" and composants["referentiel"] == "ok"
        return {
            "statut": "ok" if pret else "degrade",
            "composants": composants,
            "millesime_referentiel": millesime_referentiel,
        }

    return app
