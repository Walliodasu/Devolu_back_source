"""Le test exigé au CDC §1.6 : un `SimulationRequest` contenant `alias` ou `prenom` est rejeté en
422, rendu trivial par la décision D5 (`extra="forbid"` sur chaque modèle de
`api/schemas/entree.py`, aucun champ `alias`/`prenom` défini nulle part)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from devolu.main import create_app
from devolu.settings import Settings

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
