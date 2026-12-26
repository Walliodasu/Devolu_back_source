"""Adaptateurs AWS (ADR-016), contre un AWS simulé en mémoire par `moto` : aucun réseau, aucun
compte. La reprise d'une conversation est le même scénario que `integration/test_interrupt_resume`
(Redis), pour prouver que changer de stockage ne change pas un centime du résultat."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import boto3
import pytest
from fastapi.testclient import TestClient
from langgraph.types import Command
from moto import mock_aws

from devolu.adapters.aws import checkpoints as module_checkpoints
from devolu.adapters.aws.checkpoints import construire_checkpointer_dynamodb
from devolu.adapters.llm import router as module_router
from devolu.adapters.llm.router import LiteLLMRouter
from devolu.adapters.memory.snapshot import ReferentielSnapshot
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
from devolu.main import create_app
from devolu.settings import Settings, get_settings
from tests.helpers_llm import LLMFactice

_TABLE = "devolu-sessions"
_AS_OF = date(2026, 9, 15)


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-north-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    with mock_aws():
        yield


def _creer_table() -> None:
    boto3.client("dynamodb").create_table(
        TableName=_TABLE,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
    )


def _settings(**champs: Any) -> Settings:
    return Settings(
        _env_file=None,
        env="ci",
        millesime_referentiel="2026-09-15",
        checkpoint_backend="dynamodb",
        dynamodb_table=_TABLE,
        **champs,
    )


def _case() -> SimulationRequest:
    return SimulationRequest(
        defunt="paul",
        as_of=_AS_OF,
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


def _derouler(checkpointer: Any) -> Any:
    """Reconstruit le graphe à chaque tour, comme deux instances Lambda différentes le feraient :
    seul le checkpointer peut transporter l'état de l'une à l'autre."""

    def graphe() -> Any:
        return construire_graphe(ReferentielSnapshot(), LLMFactice(), checkpointer)

    config = {"configurable": {"thread_id": "session-1"}}
    resultat = graphe().invoke(etat_initial(_case(), "paul", _AS_OF, option_conjoint=None), config)
    assert resultat["__interrupt__"][0].value["code"] == "age_usufruitier"
    resultat = graphe().invoke(Command(resume="72 ans"), config)
    while resultat.get("__interrupt__"):
        resultat = graphe().invoke(Command(resume="non"), config)
    assert resultat["termine"] is True
    return resultat


def test_dynamodb_reprend_la_conversation_au_centime_pres(aws: None) -> None:
    from langgraph.checkpoint.memory import MemorySaver

    _creer_table()
    obtenu = fiscalite_de(_derouler(construire_checkpointer_dynamodb(_settings())))
    attendu = fiscalite_de(_derouler(MemorySaver()))

    assert obtenu is not None and attendu is not None
    assert obtenu == attendu
    assert obtenu.total > 0

    # Tout ce qui est écrit porte une date d'expiration : aucun élément ne peut rester oublié.
    elements = boto3.client("dynamodb").scan(TableName=_TABLE)["Items"]
    assert elements
    assert all("ttl" in element for element in elements)


def test_une_session_expiree_est_introuvable_meme_si_dynamodb_ne_l_a_pas_encore_effacee(
    aws: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _creer_table()
    checkpointer = construire_checkpointer_dynamodb(_settings())
    config: Any = {"configurable": {"thread_id": "session-1"}}
    _derouler(checkpointer)
    assert checkpointer.get_tuple(config) is not None

    vraie_horloge = module_checkpoints.datetime

    class DeuxHeuresPlusTard(vraie_horloge):  # type: ignore[valid-type, misc]
        @classmethod
        def now(cls, tz: Any = None) -> Any:
            return vraie_horloge.now(tz) + module_checkpoints.timedelta(seconds=7200)

    monkeypatch.setattr(module_checkpoints, "datetime", DeuxHeuresPlusTard)

    assert boto3.client("dynamodb").scan(TableName=_TABLE)["Items"], "toujours dans la table"
    assert checkpointer.get_tuple(config) is None


def test_readyz_dit_la_verite_sur_dynamodb(aws: None) -> None:
    client = TestClient(create_app(_settings()))

    sans_table = client.get("/readyz").json()
    assert sans_table["composants"]["dynamodb"] == "indisponible"
    assert "redis" not in sans_table["composants"]
    assert sans_table["statut"] == "degrade"

    _creer_table()
    avec_table = client.get("/readyz").json()
    assert avec_table["composants"]["dynamodb"] == "ok"
    assert avec_table["statut"] == "ok"


def test_le_secret_remplace_la_configuration_du_meme_nom(
    aws: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    boto3.client("secretsmanager").create_secret(
        Name="devolu/backend", SecretString=json.dumps({"neo4j_password": "depuis-le-secret"})
    )
    monkeypatch.chdir(tmp_path)  # hors de portée d'un `.env` local
    monkeypatch.setenv("DEVOLU_MILLESIME_REFERENTIEL", "2026-09-15")
    monkeypatch.setenv("DEVOLU_NEO4J_PASSWORD", "depuis-l-environnement")
    monkeypatch.setenv("DEVOLU_SECRETS_ID", "devolu/backend")
    get_settings.cache_clear()
    try:
        mot_de_passe = get_settings().neo4j_password
    finally:
        get_settings.cache_clear()

    assert mot_de_passe is not None
    assert mot_de_passe.get_secret_value() == "depuis-le-secret"


def test_sans_dossier_de_cache_rien_n_est_ecrit_sur_disque(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Le disque d'une Lambda est en lecture seule : écrire le cache y ferait échouer chaque
    réponse, après l'avoir payée."""
    appels: list[dict[str, Any]] = []

    def completion(**arguments: Any) -> SimpleNamespace:
        appels.append(arguments)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])

    monkeypatch.setattr(module_router.litellm, "completion", completion)
    monkeypatch.chdir(tmp_path)
    routeur = LiteLLMRouter(_settings(llm_cache_dir=""))

    assert routeur.completion(alias="fast", prompt="p") == "ok"
    assert routeur.completion(alias="fast", prompt="p") == "ok"
    assert len(appels) == 2
    assert list(tmp_path.iterdir()) == []
