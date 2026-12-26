"""Dépendances FastAPI (`Depends(...)`) — le seul endroit où les routeurs obtiennent un
`ReferentielReader` ou l'horloge courante, pour que les tests puissent les substituer via
`app.dependency_overrides` sans toucher aux routeurs eux-mêmes.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from functools import lru_cache

from langgraph.graph.state import CompiledStateGraph
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from devolu.adapters.llm.router import LiteLLMRouter
from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.adapters.redis.checkpoints import construire_checkpointer
from devolu.agents.graph import construire_graphe
from devolu.agents.state import SimulationState
from devolu.api.errors import ServiceIndisponible
from devolu.ports.llm import LLMRouter
from devolu.ports.referentiel import ReferentielReader
from devolu.settings import get_settings


@lru_cache
def _snapshot() -> ReferentielSnapshot:
    """Un seul chargement du référentiel pour la durée du processus (décision D2) : le YAML ne
    change qu'au redémarrage, jamais en cours de service."""
    return ReferentielSnapshot()


def get_referentiel() -> ReferentielReader:
    return _snapshot()


@lru_cache
def get_llm_router() -> LLMRouter:
    """Un seul routeur LiteLLM pour la durée du processus — voir `adapters.llm.router`, phase P6."""
    return LiteLLMRouter(get_settings())


@lru_cache
def get_graphe() -> CompiledStateGraph[SimulationState, None, SimulationState, SimulationState]:
    """Le graphe LangGraph compilé, construit une seule fois avec son checkpointer Redis (voir
    `adapters.redis.checkpoints`), ou DynamoDB sur AWS (`adapters.aws.checkpoints`) — jamais
    reconstruit par requête, comme `get_referentiel`."""
    settings = get_settings()
    if settings.checkpoint_backend == "dynamodb":
        from devolu.adapters.aws.checkpoints import construire_checkpointer_dynamodb

        return construire_graphe(
            _snapshot(), get_llm_router(), construire_checkpointer_dynamodb(settings)
        )
    try:
        checkpointer = construire_checkpointer(settings)
    except (RedisConnectionError, RedisTimeoutError) as exc:
        # Cause connue, explication utile : un 503 que le front affiche tel quel, jamais un 500
        # générique (`lru_cache` ne mémorise pas une exception : le prochain appel réessaie).
        raise ServiceIndisponible(
            "redis",
            "La conversation guidée garde son état dans Redis, qui ne répond pas : démarrez-le "
            "(commande « poe up », avec Docker) puis réessayez. Le calcul direct, lui, n'en "
            "dépend pas et reste disponible.",
        ) from exc
    return construire_graphe(_snapshot(), get_llm_router(), checkpointer)


def get_clock() -> date:
    """La date du jour, utilisée quand un cas ne fixe pas `as_of` — actuellement chaque requête le
    fixe explicitement (voir `api.schemas.entree.SimulationRequest.as_of`), donc cette dépendance
    ne sert encore à rien côté routeurs ; elle existe pour que les tests puissent geler la date
    sans monkeypatcher `datetime` directement."""
    return datetime.now(UTC).date()
