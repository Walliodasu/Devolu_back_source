"""Toute erreur API prend la forme RFC 9457 (`application/problem+json`) — jamais un corps ad hoc.

Les routes de test sont créées localement, indépendamment de `devolu.main`, pour isoler le
comportement de `install_exception_handlers` de tout ce qui viendra s'ajouter à l'application au
fil des phases suivantes.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from devolu.api.errors import PROBLEM_CONTENT_TYPE, install_exception_handlers
from devolu.domain.errors import FaitManquant


class _Corps(BaseModel):
    montant: int


def _app_de_test() -> FastAPI:
    app = FastAPI()
    install_exception_handlers(app)

    @app.get("/echoue")
    async def echoue() -> None:
        raise RuntimeError("une exception domaine imprévue")

    @app.get("/absent")
    async def absent() -> None:
        raise LookupError("jamais atteint : la 404 est levée par le routeur lui-même")

    @app.post("/valide")
    async def valide(corps: _Corps) -> dict[str, int]:
        return {"montant": corps.montant}

    @app.get("/fait-manquant")
    async def fait_manquant() -> None:
        raise FaitManquant(
            code="age_usufruitier",
            fondement_article="CGI art. 669",
            message="âge de l'usufruitier absent",
            ref="marie",
        )

    return app


def _client() -> TestClient:
    return TestClient(_app_de_test(), raise_server_exceptions=False)


def test_exception_non_geree_devient_un_probleme_500() -> None:
    reponse = _client().get("/echoue")

    assert reponse.status_code == 500
    assert reponse.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    corps = reponse.json()
    assert corps["status"] == 500
    assert corps["title"]
    # Le message brut de l'exception (potentiellement porteur d'une valeur de cas) ne doit
    # jamais atteindre le client — seul un message générique est renvoyé.
    assert "une exception domaine imprévue" not in reponse.text


def test_route_inexistante_devient_un_probleme_404() -> None:
    reponse = _client().get("/nexiste-pas")

    assert reponse.status_code == 404
    assert reponse.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)


def test_corps_invalide_devient_un_probleme_422_avec_le_detail_des_erreurs() -> None:
    reponse = _client().post("/valide", json={"montant": "pas un nombre"})

    assert reponse.status_code == 422
    assert reponse.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    corps = reponse.json()
    assert corps["type"] == "https://devolu.app/erreurs/requete-invalide"
    assert corps["erreurs"]  # le détail pydantic est transmis, pour un client développeur


def test_fait_manquant_devient_un_probleme_422_machine_lisible() -> None:
    """Contrairement à une `DomainError` générique (500), `FaitManquant` reste exploitable par un
    client sans elicitor (les routes de calcul sans état, phase P5) : `code`, `fondement_article`
    et `ref` sont exposés tels quels, jamais absorbés dans un message générique."""
    reponse = _client().get("/fait-manquant")

    assert reponse.status_code == 422
    assert reponse.headers["content-type"].startswith(PROBLEM_CONTENT_TYPE)
    corps = reponse.json()
    assert corps["type"] == "https://devolu.app/erreurs/fait-manquant"
    assert corps["code"] == "age_usufruitier"
    assert corps["fondement_article"] == "CGI art. 669"
    assert corps["ref"] == "marie"


def test_requete_valide_ne_passe_pas_par_les_gestionnaires_derreur() -> None:
    reponse = _client().post("/valide", json={"montant": 42})

    assert reponse.status_code == 200
    assert reponse.json() == {"montant": 42}
