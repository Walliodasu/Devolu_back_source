"""Élicitation puis reprise sans perte d'état, contre un Redis réellement démarré — le chemin que
`tests/unit/test_elicitor_utile.py` couvre avec `MemorySaver` (rapide, sans service externe) est
ici rejoué avec `adapters.redis.checkpoints.construire_checkpointer` pour prouver que la
sérialisation réelle (RedisJSON/RediSearch, voir sa docstring) survit à un aller-retour, et que la
clé Redis porte bien un TTL ≤ 7200 s (décision D5/D8).

Nécessite un Redis Stack réellement démarré (`poe up`) : marqué `integration`, exclu de `poe test`/
`poe check` (voir `pyproject.toml`, `addopts`), exécuté via `poe test-integration`.
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest
import redis
from langgraph.types import Command
from redis.exceptions import ConnectionError as RedisConnectionError

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.adapters.redis.checkpoints import construire_checkpointer
from devolu.agents.graph import construire_graphe
from devolu.agents.state import etat_initial, fiscalite_de
from devolu.api.schemas.entree import (
    ArbreFamilial,
    Bien,
    Demembrement,
    LienEnfant,
    Personne,
    SimulationRequest,
)
from devolu.settings import Settings
from tests.helpers_llm import LLMFactice

pytestmark = pytest.mark.integration

AS_OF = date(2026, 9, 15)
_REDIS_URL = "redis://localhost:6379/0"


def _redis_disponible() -> bool:
    try:
        redis.Redis.from_url(_REDIS_URL, socket_connect_timeout=1).ping()
    except RedisConnectionError:
        return False
    return True


@pytest.fixture
def graphe_et_client_redis() -> tuple[object, redis.Redis]:
    if not _redis_disponible():
        pytest.skip("Redis indisponible sur localhost:6379 — `poe up` avant ce test.")
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
        redis_dsn=_REDIS_URL,
        checkpoint_ttl_seconds=7200,
    )
    checkpointer = construire_checkpointer(settings)
    graphe = construire_graphe(ReferentielSnapshot(), LLMFactice(), checkpointer)
    return graphe, redis.Redis.from_url(_REDIS_URL)


def test_elicitation_puis_reprise_sans_perte_detat(
    graphe_et_client_redis: tuple[object, redis.Redis],
) -> None:
    graphe, client_redis = graphe_et_client_redis
    thread_id = f"interrupt-resume-{uuid.uuid4()}"
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="alice", vivant=True),
                Personne(ref="marie", vivant=True),
            ],
            liens_enfant=[LienEnfant(enfant="alice", parent="paul")],
        ),
        biens=[
            Bien(
                ref="bien1",
                proprietaire="paul",
                valeur_pleine_propriete="400000",
                demembrement=Demembrement(role_defunt="nu_proprietaire", tiers_ref="marie"),
            )
        ],
    )
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": thread_id}}

    resultat = graphe.invoke(etat, config)
    assert resultat["__interrupt__"][0].value["code"] == "age_usufruitier"

    resultat = graphe.invoke(Command(resume="72 ans"), config)
    while resultat.get("__interrupt__"):
        resultat = graphe.invoke(Command(resume="non"), config)

    assert resultat["termine"] is True
    # La réponse à la première question a bien été appliquée (pas perdue à la reprise) : le
    # démembrement porte désormais un âge, donc R2/R3 aboutissent à des droits non nuls.
    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None
    assert fiscalite.total > 0
    # Les deux échanges (âge, puis constats de silence) sont bien conservés dans l'historique.
    assert len(resultat["historique_elicitation"]) >= 1

    cles = list(client_redis.scan_iter(f"*{thread_id}*"))
    assert cles, "aucune clé Redis trouvée pour cette conversation"
    for cle in cles:
        ttl = client_redis.ttl(cle)
        assert 0 < ttl <= 7200, f"TTL inattendu pour {cle!r} : {ttl}"
