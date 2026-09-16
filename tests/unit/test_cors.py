"""`CORSMiddleware` (voir `main.py::create_app`) — dette bloquante pour F0 du front Angular
(`.claude/TODO.md`, lot F) : sans lui, aucune requête émise par `ng serve` (`http://localhost:4200`)
n'atteint l'API, le navigateur bloquant la réponse avant même qu'elle n'arrive au code applicatif.

Ces tests vérifient le comportement du navigateur tel qu'il découle de la configuration, pas
seulement que le middleware est présent : une préflight réussie mais avec les mauvais en-têtes
laisserait le front bloqué exactement de la même façon qu'une absence totale de CORS.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from devolu.main import create_app
from devolu.settings import Settings

_ORIGINE_AUTORISEE = "http://localhost:4200"
_ORIGINE_INCONNUE = "https://attaquant.example"


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_preflight_depuis_lorigine_angular_recoit_les_bons_en_tetes(
    settings_test: Settings,
) -> None:
    """Une préflight `OPTIONS` telle qu'un navigateur l'émettrait avant un `POST /v1/simulation`
    en JSON depuis `ng serve` : doit être acceptée, avec l'origine reflétée explicitement (jamais
    `*`, cohérent avec `allow_credentials=False` mais une liste d'origines explicite) et la méthode
    `POST` listée."""
    reponse = _client(settings_test).options(
        "/v1/simulation",
        headers={
            "Origin": _ORIGINE_AUTORISEE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert reponse.status_code == 200
    assert reponse.headers["access-control-allow-origin"] == _ORIGINE_AUTORISEE
    methodes_autorisees = {
        m.strip() for m in reponse.headers["access-control-allow-methods"].split(",")
    }
    assert "POST" in methodes_autorisees
    assert "access-control-allow-credentials" not in reponse.headers


def test_preflight_depuis_une_origine_non_autorisee_est_refusee(settings_test: Settings) -> None:
    """Une origine absente de `settings.cors_origins` ne doit recevoir aucun en-tête
    `Access-Control-Allow-Origin` : c'est ce qui fait échouer la requête côté navigateur, jamais un
    filtrage applicatif côté serveur (le serveur répond, le navigateur bloque la lecture)."""
    reponse = _client(settings_test).options(
        "/v1/simulation",
        headers={
            "Origin": _ORIGINE_INCONNUE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert "access-control-allow-origin" not in reponse.headers


def test_requete_reelle_depuis_lorigine_angular_recoit_len_tete_dorigine(
    settings_test: Settings,
) -> None:
    """Au-delà de la préflight : la réponse réelle (`GET /healthz` ici, `POST /v1/simulation` en
    pratique) doit elle aussi porter `Access-Control-Allow-Origin`, sans quoi le navigateur rejette
    la réponse déjà reçue."""
    reponse = _client(settings_test).get("/healthz", headers={"Origin": _ORIGINE_AUTORISEE})

    assert reponse.status_code == 200
    assert reponse.headers["access-control-allow-origin"] == _ORIGINE_AUTORISEE


def test_requete_reelle_depuis_une_origine_non_autorisee_nest_pas_marquee_cors(
    settings_test: Settings,
) -> None:
    """Le serveur répond normalement (Starlette ne bloque rien côté serveur) mais omet l'en-tête
    qui autoriserait un navigateur à exposer la réponse au script appelant."""
    reponse = _client(settings_test).get("/healthz", headers={"Origin": _ORIGINE_INCONNUE})

    assert reponse.status_code == 200
    assert "access-control-allow-origin" not in reponse.headers


def test_aucun_en_tete_de_credentials_nest_jamais_envoye(settings_test: Settings) -> None:
    """`allow_credentials=False` (voir la docstring de `create_app`) : la conversation
    (`POST /v1/conversation`) identifie la session par `session_id` dans l'URL, jamais par un
    cookie — vérifie qu'aucune réponse, y compris une préflight autorisée, ne prétend accepter des
    identifiants, ce qui forcerait `fetch`/`HttpClient` à devoir passer `withCredentials`."""
    client = _client(settings_test)

    preflight = client.options(
        "/v1/conversation",
        headers={
            "Origin": _ORIGINE_AUTORISEE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    reelle = client.get("/healthz", headers={"Origin": _ORIGINE_AUTORISEE})

    assert "access-control-allow-credentials" not in preflight.headers
    assert "access-control-allow-credentials" not in reelle.headers


def test_content_type_est_autorise_en_preflight_pour_un_corps_json(
    settings_test: Settings,
) -> None:
    """`allow_headers=["Content-Type"]` : c'est le seul en-tête non trivial qu'un `HttpClient`
    Angular ajoute pour un `POST` JSON (`Content-Type: application/json`) sans intercepteur
    personnalisé — doit passer la préflight."""
    reponse = _client(settings_test).options(
        "/v1/simulation",
        headers={
            "Origin": _ORIGINE_AUTORISEE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert reponse.status_code == 200
    en_tetes_autorises = {
        h.strip().lower() for h in reponse.headers["access-control-allow-headers"].split(",")
    }
    assert "content-type" in en_tetes_autorises


def test_un_en_tete_personnalise_hors_liste_est_refuse_en_preflight(
    settings_test: Settings,
) -> None:
    """Constat, pas un bug : un en-tête que le front n'envoie pas aujourd'hui (ex. `Authorization`,
    pour une future authentification) échouerait la préflight tant que `allow_headers` ne le liste
    pas explicitement — sert de garde-fou si un intercepteur Angular en ajoute un plus tard sans
    mettre à jour `settings.cors_origins`/`main.py` en conséquence."""
    reponse = _client(settings_test).options(
        "/v1/simulation",
        headers={
            "Origin": _ORIGINE_AUTORISEE,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert reponse.status_code == 400
