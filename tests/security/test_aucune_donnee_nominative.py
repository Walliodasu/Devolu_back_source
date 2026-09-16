"""Le test exigé au CDC §1.6 : un `SimulationRequest` contenant `alias` ou `prenom` est rejeté en
422, rendu trivial par la décision D5 (`extra="forbid"` sur chaque modèle de
`api/schemas/entree.py`, aucun champ `alias`/`prenom` défini nulle part)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.agents.graph import construire_graphe
from devolu.api.deps import get_graphe
from devolu.main import create_app
from devolu.settings import Settings
from tests.helpers_llm import LLMFactice

_ENTREE_MINIMALE: dict[str, object] = {
    "defunt": "paul",
    "as_of": "2026-09-15",
    "famille": {
        "personnes": [
            {"ref": "paul", "vivant": False},
            {"ref": "alice", "vivant": True},
        ],
        "liens_enfant": [{"enfant": "alice", "parent": "paul"}],
    },
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    return TestClient(create_app(settings))


def test_alias_sur_une_personne_est_rejete_en_422(client: TestClient) -> None:
    entree = {
        **_ENTREE_MINIMALE,
        "famille": {
            **_ENTREE_MINIMALE["famille"],  # type: ignore[dict-item]
            "personnes": [
                {"ref": "paul", "vivant": False, "alias": "Paul Dupont"},
                {"ref": "alice", "vivant": True},
            ],
        },
    }
    reponse = client.post("/v1/simulation", json=entree)
    assert reponse.status_code == 422


def test_prenom_sur_une_personne_est_rejete_en_422(client: TestClient) -> None:
    entree = {
        **_ENTREE_MINIMALE,
        "famille": {
            **_ENTREE_MINIMALE["famille"],  # type: ignore[dict-item]
            "personnes": [
                {"ref": "paul", "vivant": False, "prenom": "Paul"},
                {"ref": "alice", "vivant": True},
            ],
        },
    }
    reponse = client.post("/v1/simulation", json=entree)
    assert reponse.status_code == 422


def test_champ_inconnu_au_niveau_racine_est_rejete_en_422(client: TestClient) -> None:
    entree = {**_ENTREE_MINIMALE, "commentaire_libre": "Paul Dupont, décédé le 15/09/2026"}
    reponse = client.post("/v1/simulation", json=entree)
    assert reponse.status_code == 422


def test_entree_sans_champ_nominatif_est_acceptee(client: TestClient) -> None:
    """Contre-épreuve : la même entrée, sans champ superflu, doit passer la validation — sinon les
    trois tests ci-dessus ne prouveraient rien de spécifique à un champ nominatif."""
    reponse = client.post("/v1/simulation", json=_ENTREE_MINIMALE)
    assert reponse.status_code == 200


def test_un_ref_nominatif_est_rejete_en_422(client: TestClient) -> None:
    """Correctif trouvé en vérification indépendante (P6) : `ref` n'est qu'une convention
    d'opacité tant qu'aucune validation ne la fait respecter — rien n'empêchait un appelant de
    saisir un nom réel comme identifiant ("Marie-Dupont" plutôt que "paul"). Ce `ref` aurait
    ensuite traversé `LigneCalcul.libelle` jusqu'au prompt non gardé d'`agents/nodes/redactor.py`
    (qui se dispense volontairement d'`adapters.llm.guards.valider_valeurs`, au motif qu'une
    `LigneCalcul` ne contient jamais un champ saisi librement — vrai seulement si `ref` lui-même
    est contraint). Voir `domain.values.REF_PATTERN`, appliqué ici à la frontière HTTP."""
    entree = {
        **_ENTREE_MINIMALE,
        "famille": {
            **_ENTREE_MINIMALE["famille"],  # type: ignore[dict-item]
            "personnes": [
                {"ref": "Marie-Dupont", "vivant": False},
                {"ref": "alice", "vivant": True},
            ],
        },
        "defunt": "Marie-Dupont",
    }
    reponse = client.post("/v1/simulation", json=entree)
    assert reponse.status_code == 422


@pytest.fixture(scope="module")
def client_conversation() -> TestClient:
    """`POST /v1/conversation` (phase P6) — un client dédié, avec `get_graphe` substitué par un
    graphe `MemorySaver`/`LLMFactice` (voir `tests/integration/test_conversation_endpoint.py`,
    même convention), pour ne dépendre ni de Redis ni d'une clé LLM réelle. Ce fichier ne couvrait
    jusqu'ici que `/v1/simulation` (routes sans état, P5) — trouvé en vérification indépendante de
    P6 : rien ne garantissait que `api.schemas.conversation.ConversationRequest` (l'entrée
    conversationnelle, structurellement proche mais distincte de `SimulationRequest`) respectait
    la même promesse D5, et un défaut réel y a été trouvé (`ConversationRequest.defunt` important
    par erreur le `Ref` non contraint de `domain.values` plutôt que celui, contraint,
    d'`api.schemas.entree` — corrigé)."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    app = create_app(settings)
    graphe = construire_graphe(ReferentielSnapshot(), LLMFactice(), MemorySaver())
    app.dependency_overrides[get_graphe] = lambda: graphe
    return TestClient(app)


def test_alias_sur_une_personne_est_rejete_en_422_conversation(
    client_conversation: TestClient,
) -> None:
    entree = {
        **_ENTREE_MINIMALE,
        "famille": {
            **_ENTREE_MINIMALE["famille"],  # type: ignore[dict-item]
            "personnes": [
                {"ref": "paul", "vivant": False, "alias": "Paul Dupont"},
                {"ref": "alice", "vivant": True},
            ],
        },
    }
    reponse = client_conversation.post("/v1/conversation", json=entree)
    assert reponse.status_code == 422


def test_champ_inconnu_au_niveau_racine_est_rejete_en_422_conversation(
    client_conversation: TestClient,
) -> None:
    entree = {**_ENTREE_MINIMALE, "commentaire_libre": "Paul Dupont, décédé le 15/09/2026"}
    reponse = client_conversation.post("/v1/conversation", json=entree)
    assert reponse.status_code == 422


def test_un_ref_nominatif_est_rejete_en_422_conversation(client_conversation: TestClient) -> None:
    """Le défaut précis trouvé sur `ConversationRequest.defunt` (voir la docstring de
    `client_conversation`) : sans le correctif, ce `defunt` nominatif passait la validation."""
    entree = {**_ENTREE_MINIMALE, "defunt": "Marie-Dupont"}
    reponse = client_conversation.post("/v1/conversation", json=entree)
    assert reponse.status_code == 422


def test_entree_sans_champ_nominatif_est_acceptee_conversation(
    client_conversation: TestClient,
) -> None:
    """Contre-épreuve, comme pour `/v1/simulation` ci-dessus."""
    with client_conversation.stream(
        "POST", "/v1/conversation", json=_ENTREE_MINIMALE
    ) as reponse:
        assert reponse.status_code == 200


def test_schema_openapi_ne_declare_aucun_champ_alias_ou_prenom() -> None:
    """Preuve structurelle, indépendante d'une requête HTTP : le schéma généré depuis
    `SimulationRequest` (voir `api/schemas/entree.py`) ne définit ces champs nulle part, sur
    aucun modèle — pas seulement qu'ils sont refusés à l'exécution."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    schema = create_app(settings).openapi()
    for nom_schema, definition in schema.get("components", {}).get("schemas", {}).items():
        proprietes = definition.get("properties", {})
        assert "alias" not in proprietes, f"{nom_schema} déclare un champ 'alias'"
        assert "prenom" not in proprietes, f"{nom_schema} déclare un champ 'prenom'"
