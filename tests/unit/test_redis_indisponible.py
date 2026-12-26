"""Redis arrêté : la conversation guidée répond 503 `service-indisponible`, lisible par le front.

Deux formes de panne arrivent en pratique — refus de connexion (`ConnectionError`) et délai de
connexion dépassé (`TimeoutError`, depuis que le checkpointer borne ce délai à 1 s). Les deux
doivent donner le même 503 ; la seconde tombait en 500 générique, constaté à l'écran.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from devolu.api import deps
from devolu.main import create_app
from devolu.settings import get_settings

_CAS_MINIMAL = {
    "as_of": "2026-09-15",
    "defunt": "p",
    "personnes": [{"ref": "p", "date_deces": "2026-09-15"}],
    "liens": [],
    "biens": [],
}


@pytest.fixture(autouse=True)
def _graphe_non_memorise(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Seul réglage sans valeur par défaut : sans lui, ce test exigerait un `.env`, absent en CI.
    monkeypatch.setenv("DEVOLU_MILLESIME_REFERENTIEL", "2026-09-15")
    get_settings.cache_clear()
    deps.get_graphe.cache_clear()
    yield
    deps.get_graphe.cache_clear()
    get_settings.cache_clear()


@pytest.mark.parametrize("panne", [RedisConnectionError, RedisTimeoutError])
def test_redis_injoignable_donne_un_503_explicite_avec_cors(
    monkeypatch: pytest.MonkeyPatch, panne: type[Exception]
) -> None:
    def _checkpointer_en_panne(_settings: object) -> None:
        raise panne("Redis injoignable")

    monkeypatch.setattr(deps, "construire_checkpointer", _checkpointer_en_panne)
    origine = get_settings().cors_origins[0]
    client = TestClient(create_app(), raise_server_exceptions=False)

    reponse = client.post("/v1/conversation", json=_CAS_MINIMAL, headers={"Origin": origine})

    assert reponse.status_code == 503
    corps = reponse.json()
    assert corps["type"] == "https://devolu.app/erreurs/service-indisponible"
    assert "Redis" in corps["detail"]
    # Sans cet en-tête, le navigateur masque le corps et le front ne voit qu'une « erreur CORS ».
    assert reponse.headers["access-control-allow-origin"] == origine
