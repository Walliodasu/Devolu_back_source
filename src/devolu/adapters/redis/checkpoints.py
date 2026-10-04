"""Le checkpointer Redis — persiste `agents.state.SimulationState` entre deux requêtes HTTP d'une
même conversation (`POST /v1/conversation`, `POST /v1/conversation/{sid}/repondre`), le temps
qu'un `interrupt()` (`agents/nodes/elicitor.py`, `agents/nodes/adversary.py`) attende une réponse.

TTL 2 h posé à l'écriture (décision D5/D8, `Settings.checkpoint_ttl_seconds`), pas seulement
documenté : une conversation abandonnée s'efface d'elle-même, jamais conservée indéfiniment.
`session_id` est un `uuid4` anonyme (`api/routers/conversation.py`), jamais dérivé d'une donnée du
cas — la clé Redis elle-même ne porte donc aucune information nominative, en plus du contenu déjà
garanti sans prénom par `SimulationState` (voir sa docstring, décision D5).

Allowlist explicite des types applicatifs sérialisés (`Question`, `EchangeElicitation`,
`SimulationRequest`, `LigneCalcul`, `Liquidation`, `MasseCivile`, `Fiscalite`, `DroitsHeritier`) :
LangGraph accepte aujourd'hui n'importe quel type via son défaut `dataclasses.is_dataclass`, mais
avertit que cette permissivité sera retirée (`LANGGRAPH_STRICT_MSGPACK`) — la fixer maintenant
évite une rupture silencieuse lors d'une future mise à jour de LangGraph.
"""

from __future__ import annotations

from langgraph.checkpoint.redis import RedisSaver
from langgraph.checkpoint.redis.jsonplus_redis import JsonPlusRedisSerializer

from devolu.settings import Settings

_MODULES_AUTORISES: list[tuple[str, ...]] = [
    ("devolu.agents.state", "Question"),
    ("devolu.agents.state", "EchangeElicitation"),
    ("devolu.api.schemas.entree",),
    ("devolu.domain.trace", "LigneCalcul"),
    ("devolu.domain.resolvers.r2_liquidation", "Liquidation"),
    ("devolu.domain.resolvers.r2_liquidation", "MasseCivile"),
    ("devolu.domain.resolvers.r3_fiscalite", "Fiscalite"),
    ("devolu.domain.resolvers.r3_fiscalite", "DroitsHeritier"),
]


def construire_checkpointer(settings: Settings) -> RedisSaver:
    """Construit le `RedisSaver`. `close()` n'est pas nécessaire côté appelant : `RedisSaver` gère
    sa propre connexion (voir `api/deps.py`, qui en garde une seule instance pour tout le
    processus, comme pour `ReferentielReader`)."""
    saver = RedisSaver(
        redis_url=settings.redis_dsn,
        # Délai de connexion borné : un hôte Redis injoignable (paquets ignorés, pas de refus)
        # bloquerait sinon la requête jusqu'au délai TCP du système avant le 503 « service
        # indisponible ».
        connection_args={"socket_connect_timeout": 1},
        ttl={"default_ttl": settings.checkpoint_ttl_seconds / 60, "refresh_on_read": False},
    )
    # `BaseRedisSaver.__init__` impose `JsonPlusRedisSerializer()` (voir sa docstring) : on ne le
    # remplace pas par un `JsonPlusSerializer` générique, on ne fait qu'y ajouter l'allowlist,
    # pour garder le comportement Redis-spécifique (encodage des clés RedisJSON/RediSearch).
    saver.serde = JsonPlusRedisSerializer(allowed_msgpack_modules=_MODULES_AUTORISES)
    saver.setup()
    return saver
