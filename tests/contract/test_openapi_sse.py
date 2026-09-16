"""`_reponses_sse` (`api.routers.conversation`) et `_generer_openapi` (`main.py`) — dette payée le
2026-09-16 (`.claude/TODO.md`, lot F) : avant ce correctif, `POST /v1/conversation` et
`POST /v1/conversation/{session_id}/repondre` déclaraient `application/json` avec un schéma vide
dans `openapi.json`, alors qu'elles ne répondent qu'en `text/event-stream` — une violation
silencieuse de la garantie D11/ADR-011 (« toute rupture de contrat est un diff d'`openapi.json` en
CI, jamais découverte à l'exécution »). `tests/contract/test_openapi_stable.py` verrouille le
schéma entier contre un instantané versionné (régression) ; ce fichier-ci vérifie la *forme*
attendue indépendamment de l'instantané, pour qu'un instantané mis à jour sans regarder son contenu
ne puisse pas faire disparaître silencieusement ce que ce lot a corrigé.
"""

from __future__ import annotations

from typing import Any

from devolu.main import create_app
from devolu.settings import Settings

_EVENEMENTS_CONVERSATION = (
    "EvenementSession",
    "QuestionOut",
    "ResultatConversation",
    "EvenementErreur",
)
_EVENEMENTS_REPONDRE = ("QuestionOut", "ResultatConversation", "EvenementErreur")


def _schema(settings_test: Settings) -> dict[str, Any]:
    return create_app(settings_test).openapi()


def test_v1_conversation_ne_declare_que_text_event_stream(settings_test: Settings) -> None:
    """Avant le correctif, FastAPI ajoutait de lui-même une alternative `application/json` (le
    mécanisme d'enregistrement de `responses={"model": ...}` suppose une réponse JSON) — jamais
    produite par cette route, qui ne répond qu'en SSE."""
    operation = _schema(settings_test)["paths"]["/v1/conversation"]["post"]
    contenu = operation["responses"]["200"]["content"]

    assert set(contenu) == {"text/event-stream"}
    assert "application/json" not in contenu


def test_v1_conversation_oneof_liste_les_quatre_evenements_dans_lordre_demission(
    settings_test: Settings,
) -> None:
    """`_flux_avec_session_id` (routers/conversation.py) émet toujours `session` en premier, sans
    condition, avant de déléguer à `_flux` qui produit ensuite `question`, `resultat` ou `erreur`
    — l'ordre du `oneOf` documenté doit refléter cette réalité, pas une convention arbitraire.
    Vérifié empiriquement côté exécution réelle par
    `tests/integration/test_conversation_endpoint.py::test_conversation_pose_une_question_puis_aboutit_apres_reponses`
    (`noms[0] == "session"`)."""
    operation = _schema(settings_test)["paths"]["/v1/conversation"]["post"]
    schema_oneof = operation["responses"]["200"]["content"]["text/event-stream"]["schema"]["oneOf"]

    refs = [entree["$ref"].rsplit("/", 1)[-1] for entree in schema_oneof]
    assert refs == list(_EVENEMENTS_CONVERSATION)


def test_repondre_ne_declare_que_text_event_stream_et_jamais_evenement_session(
    settings_test: Settings,
) -> None:
    """`.../repondre` reprend une session déjà ouverte : elle ne doit jamais pouvoir réémettre
    `EvenementSession` (voir la docstring de ce schéma), contrairement à `POST /v1/conversation`."""
    operation = _schema(settings_test)["paths"]["/v1/conversation/{session_id}/repondre"]["post"]
    contenu = operation["responses"]["200"]["content"]

    assert set(contenu) == {"text/event-stream"}
    assert "application/json" not in contenu

    refs = [
        entree["$ref"].rsplit("/", 1)[-1]
        for entree in contenu["text/event-stream"]["schema"]["oneOf"]
    ]
    assert refs == list(_EVENEMENTS_REPONDRE)
    assert "EvenementSession" not in refs


def test_les_quatre_schemas_devenement_sont_completement_developpes(
    settings_test: Settings,
) -> None:
    """Les `$ref` ci-dessus ne doivent pointer dans le vide : `_reponses_sse` passe l'union des
    modèles via `"model"` précisément pour forcer FastAPI à les développer entièrement dans
    `components.schemas` — un client qui génère du code depuis `openapi.json`
    (`openapi-typescript`, voir `.claude/TODO.md`, F0) doit y trouver des types concrets."""
    composants = _schema(settings_test)["components"]["schemas"]

    for nom in _EVENEMENTS_CONVERSATION:
        assert nom in composants, f"{nom} absent de components.schemas"
        assert "properties" in composants[nom], f"{nom} est un $ref sans définition développée"

    assert set(composants["EvenementSession"]["properties"]) == {"session_id"}
    assert set(composants["EvenementErreur"]["properties"]) == {"type", "title", "detail"}
    assert composants["EvenementSession"]["required"] == ["session_id"]
    assert set(composants["EvenementErreur"]["required"]) == {"type", "title", "detail"}


def test_openapi_est_mis_en_cache_par_instance_dapplication(settings_test: Settings) -> None:
    """`_generer_openapi` ne régénère qu'une fois par `app` (`if app.openapi_schema: return ...`,
    voir `main.py`) : deux appels sur la même instance doivent renvoyer le même objet, jamais un
    objet reconstruit. `create_app()` étant appelé une fois par test (voir `_schema_actuel()` de
    `test_openapi_stable.py` et `scripts/export_openapi.py`), ce cache par-instance ne peut pas
    fuiter un schéma périmé entre deux apps : il n'y a jamais deux générations de routes sur la
    même instance en dehors des tests."""
    app = create_app(settings_test)

    premier = app.openapi()
    second = app.openapi()

    assert premier is second


def test_les_routes_de_calcul_restent_en_application_json(settings_test: Settings) -> None:
    """Garde-fou de non-régression croisé : le correctif SSE ne doit pas avoir touché les routes
    sans état (`/v1/simulation` etc.), qui doivent rester purement JSON."""
    operation = _schema(settings_test)["paths"]["/v1/simulation"]["post"]
    contenu = operation["responses"]["200"]["content"]

    assert set(contenu) == {"application/json"}
