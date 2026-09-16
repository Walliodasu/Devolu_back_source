"""`POST /v1/conversation` (SSE) et `POST /v1/conversation/{session_id}/repondre` — la couche HTTP
de la phase P6. `MemorySaver` plutôt que Redis : ce fichier vérifie le contrat HTTP (événements SSE,
codes de statut), pas la persistance réelle (voir `tests/integration/test_interrupt_resume.py`,
seul test qui a besoin d'un Redis réellement démarré).
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.agents.graph import construire_graphe
from devolu.api.deps import get_graphe
from devolu.main import create_app
from devolu.settings import Settings
from tests.helpers_llm import LLMFactice

_CAS_SIMPLE: dict[str, object] = {
    "defunt": "paul",
    "as_of": "2026-09-15",
    "famille": {
        "personnes": [
            {"ref": "paul", "vivant": False},
            {"ref": "alice", "vivant": True},
        ],
        "liens_enfant": [{"enfant": "alice", "parent": "paul"}],
    },
    "biens": [{"ref": "bien1", "proprietaire": "paul", "valeur_pleine_propriete": "100000"}],
}


def _client() -> TestClient:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    app = create_app(settings)
    graphe = construire_graphe(ReferentielSnapshot(), LLMFactice(), MemorySaver())
    app.dependency_overrides[get_graphe] = lambda: graphe
    return TestClient(app)


def _evenements(lignes: list[str]) -> list[tuple[str, dict[str, object]]]:
    resultat = []
    nom = None
    for ligne in lignes:
        if ligne.startswith("event: "):
            nom = ligne.removeprefix("event: ")
        elif ligne.startswith("data: ") and nom is not None:
            resultat.append((nom, json.loads(ligne.removeprefix("data: "))))
    return resultat


def test_conversation_pose_une_question_puis_aboutit_apres_reponses() -> None:
    client = _client()

    with client.stream("POST", "/v1/conversation", json=_CAS_SIMPLE) as reponse:
        assert reponse.status_code == 200
        evenements = _evenements(list(reponse.iter_lines()))

    noms = [nom for nom, _ in evenements]
    assert noms[0] == "session"
    session_id = evenements[0][1]["session_id"]
    assert noms[1] == "question"  # aucune donation déclarée (agent adverse)

    for _ in range(2):  # aucune donation, puis aucun contrat d'assurance-vie
        with client.stream(
            "POST", f"/v1/conversation/{session_id}/repondre", json={"reponse": "non"}
        ) as reponse:
            assert reponse.status_code == 200
            evenements = _evenements(list(reponse.iter_lines()))

    assert evenements[-1][0] == "resultat"
    assert "fiscalite" in evenements[-1][1]
    assert "rapport" in evenements[-1][1]


def test_repondre_a_une_session_inexistante_renvoie_404() -> None:
    client = _client()

    reponse = client.post("/v1/conversation/session-inexistante/repondre", json={"reponse": "non"})

    assert reponse.status_code == 404
    corps = reponse.json()
    assert corps["type"] == "https://devolu.app/erreurs/session-introuvable"


def test_configuration_non_geree_devient_un_evenement_erreur_pas_une_connexion_rompue() -> None:
    """Correctif trouvé en vérifiant contre le serveur HTTP réel plutôt qu'en supposant que les
    gestionnaires d'erreur globaux (`api.errors`) s'appliquent aussi en cours de flux SSE : une
    fois le statut 200 envoyé, une exception non rattrapée dans le générateur casse la connexion
    (`RuntimeError: response already started`) au lieu de devenir un `ProblemDetail` propre — voir
    `api.routers.conversation._flux`."""
    client = _client()
    cas_avec_canal_partage: dict[str, object] = {
        **_CAS_SIMPLE,
        "contrats": [
            {
                "ref": "c1",
                "souscripteur": "paul",
                "primes": [
                    {
                        "ref": "p1",
                        "montant": "130500",
                        "date_versement": "2026-09-15",
                        "age_souscripteur_au_versement": 75,
                    }
                ],
                "beneficiaires": ["alice"],
            }
        ],
    }

    with client.stream("POST", "/v1/conversation", json=cas_avec_canal_partage) as reponse:
        assert reponse.status_code == 200
        evenements = _evenements(list(reponse.iter_lines()))

    noms = [nom for nom, _ in evenements]
    assert "erreur" in noms
    _, donnees_erreur = next(e for e in evenements if e[0] == "erreur")
    assert donnees_erreur["type"] == "https://devolu.app/erreurs/configuration-non-geree"
