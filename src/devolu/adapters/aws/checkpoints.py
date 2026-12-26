"""Le checkpointer DynamoDB — équivalent sur AWS d'`adapters.redis.checkpoints` (ADR-016).

Redis impose un serveur allumé en permanence, donc facturé en permanence ; DynamoDB se paie à la
requête et ne coûte rien au repos. Une différence compte pour ce projet : Redis efface une clé à
la seconde où son TTL expire, DynamoDB la supprime en arrière-plan, parfois des jours plus tard.
`_DynamoDBSaverExpirant` refuse donc de relire un état expiré, même encore présent dans la table :
une session de plus de deux heures est introuvable, avec l'un comme avec l'autre.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import CheckpointTuple
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph_checkpoint_aws import DynamoDBSaver

from devolu.agents.state import MODULES_AUTORISES
from devolu.settings import Settings


class _DynamoDBSaverExpirant(DynamoDBSaver):  # type: ignore[misc]  # paquet non typé
    def __init__(self, *, table_name: str, ttl_seconds: int) -> None:
        super().__init__(
            table_name=table_name,
            ttl_seconds=ttl_seconds,
            # Une réponse peut suivre la question de quelques millisecondes, sur une autre
            # instance : une lecture non cohérente pourrait ne pas encore voir l'état écrit.
            consistent_read=True,
            enable_checkpoint_compression=True,
        )
        self._duree_de_vie = timedelta(seconds=ttl_seconds)
        self.serde = JsonPlusSerializer(allowed_msgpack_modules=MODULES_AUTORISES)
        self.serializer.serde = self.serde

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        trouve: CheckpointTuple | None = super().get_tuple(config)
        if trouve is None:
            return None
        ecrit_le = datetime.fromisoformat(trouve.checkpoint["ts"])
        if datetime.now(UTC) - ecrit_le >= self._duree_de_vie:
            return None
        return trouve


def construire_checkpointer_dynamodb(settings: Settings) -> DynamoDBSaver:
    """Construit le checkpointer. Aucun appel réseau ici : la table est créée par CloudFormation
    (`infra/backend.yaml`), jamais par l'application, qui n'en a pas le droit."""
    if settings.dynamodb_table is None:
        raise ValueError("DEVOLU_DYNAMODB_TABLE est requis avec DEVOLU_CHECKPOINT_BACKEND=dynamodb")
    return _DynamoDBSaverExpirant(
        table_name=settings.dynamodb_table, ttl_seconds=settings.checkpoint_ttl_seconds
    )


def table_disponible(nom: str) -> bool:
    """Pour `/readyz` : la table existe et répond. Ne lève jamais."""
    import boto3
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError

    config = Config(connect_timeout=1, read_timeout=2, retries={"total_max_attempts": 1})
    try:
        client = boto3.client("dynamodb", config=config)
        return bool(client.describe_table(TableName=nom)["Table"]["TableStatus"] == "ACTIVE")
    except (BotoCoreError, ClientError):
        return False
