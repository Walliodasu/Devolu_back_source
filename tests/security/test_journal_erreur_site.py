"""`POST /v1/journal/erreur-site` est publique et écrit dans les journaux : son schéma est la seule
barrière entre un rapport d'erreur et une donnée de cas journalisée."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from devolu.main import create_app
from devolu.settings import Settings

_CHEMIN = "/v1/journal/erreur-site"
_RAPPORT = {
    "page": "resultat",
    "type_erreur": "TypeError",
    "version": "7150107",
    "fichier": "chunk-AB12CD34.js",
    "ligne": 1,
    "colonne": 48213,
}


@pytest.fixture
def client(settings_test: Settings) -> TestClient:
    return TestClient(create_app(settings_test))


def test_un_rapport_valide_est_journalise(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()

    reponse = client.post(_CHEMIN, json=_RAPPORT)

    assert reponse.status_code == 204
    assert reponse.content == b""
    ligne = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    del ligne["timestamp"]
    assert ligne == {
        "event": "erreur_site",
        "level": "error",
        "page": "resultat",
        "type_exception": "TypeError",
        "version_site": "7150107",
        "fichier_js": "chunk-AB12CD34.js",
        "ligne_js": 1,
        "colonne_js": 48213,
    }


def test_l_emplacement_du_code_est_facultatif(client: TestClient) -> None:
    rapport = {"page": "autre", "type_erreur": "HttpErrorResponse", "version": "dev"}

    assert client.post(_CHEMIN, json=rapport).status_code == 204


@pytest.mark.parametrize(
    "ajout",
    [
        {"message": "Alice possède 123456 euros"},
        {"page": "/resultat?montant=123456"},
        {"type_erreur": "Alice possède 123456 euros"},
        {"type_erreur": "TypeError\n{}"},
        {"type_erreur": "TypeError\n"},
        {"type_erreur": "A" * 60 + "Error"},
        {"version": "Alice"},
        {"fichier": "Alice.js"},
        {"fichier": "https://exemple.fr/main-AB12CD34.js"},
        {"ligne": "Alice"},
        {"colonne": 0},
    ],
)
def test_tout_autre_contenu_est_refuse_et_rien_n_est_journalise(
    client: TestClient, capsys: pytest.CaptureFixture[str], ajout: dict[str, object]
) -> None:
    capsys.readouterr()

    reponse = client.post(_CHEMIN, json=_RAPPORT | ajout)

    assert reponse.status_code == 422
    assert capsys.readouterr().out == ""
