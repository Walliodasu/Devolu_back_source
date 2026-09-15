"""`POST /v1/simulation` rejoué contre les 9 cas du jeu de référence — critère de sortie L6 (CDC
semaine 7) : une réponse complète et sourcée en moins de 1,5 s (mesuré p95 sur les 9 cas, pas sur
un seul cas isolé).

Ne revalide pas les montants au centime (déjà couvert par `tests/eval/test_golden_set.py`, qui
appelle les résolveurs directement) : ce test-ci vérifie la couche HTTP elle-même — sérialisation,
codes de statut, présence du millésime et des mentions légales — et la latence.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from devolu.main import create_app
from devolu.settings import Settings

_RACINE_CAS = Path(__file__).parent.parent.parent / "eval" / "cases"

_CAS_IDS = [
    "01-socle",
    "02-separation-de-biens",
    "03-representation-une-souche",
    "04-representation-deux-niveaux",
    "05-donation-12-ans",
    "06-donation-16-ans",
    "09-assurance-vie-eclatee",
    "10-demembrement-67-ans",
    "12-bel-enfant",
]


def _entree_brute(id_cas: str) -> dict[str, object]:
    """Le corps JSON brut de `EntreeCas.entree`, adapté à `SimulationRequest` (voir
    `api/schemas/entree.py`, docstring : structurellement proche, pas identique par contrat).
    Deux écarts, aucun exploité par un résolveur aujourd'hui (`Personne.date_naissance` comme
    `age_a_la_reference` restent inertes tant qu'aucun résolveur n'appelle `age_revolu`) :
    `age_a_la_reference` (jeu de référence) n'a pas d'équivalent API et est supprimé ;
    `age_usufruitier_a_la_reference` (démembrement) est renommé `age_usufruitier`, le seul des deux
    à alimenter réellement R2."""
    chemin = _RACINE_CAS / f"{id_cas}.json"
    cas = json.loads(chemin.read_text(encoding="utf-8"))
    entree = cas["entree"]

    for personne in entree["famille"]["personnes"]:
        personne.pop("age_a_la_reference", None)
    for bien in entree.get("biens", []):
        demembrement = bien.get("demembrement")
        if demembrement is not None and "age_usufruitier_a_la_reference" in demembrement:
            demembrement["age_usufruitier"] = demembrement.pop("age_usufruitier_a_la_reference")

    return entree  # type: ignore[no-any-return]


@pytest.fixture(scope="module")
def client() -> TestClient:
    # Construit ses propres `Settings` plutôt que de dépendre de la fixture `settings_test`
    # (portée fonction, `tests/conftest.py`) : ce module veut un client HTTP unique pour toute sa
    # durée, pour ne payer le chargement du référentiel qu'une fois sur les 9 cas.
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    return TestClient(create_app(settings))


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_simulation_repond_200_et_complete(id_cas: str, client: TestClient) -> None:
    reponse = client.post("/v1/simulation", json=_entree_brute(id_cas))

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert corps["millesime_referentiel"]
    assert corps["mentions_legales"]["texte"]
    assert "fiscalite" in corps
    assert corps["fiscalite"]["total"] is not None


def test_simulation_p95_sous_1_5s_sur_les_9_cas(client: TestClient) -> None:
    durees: list[float] = []
    for id_cas in _CAS_IDS:
        corps = _entree_brute(id_cas)
        debut = time.perf_counter()
        reponse = client.post("/v1/simulation", json=corps)
        durees.append(time.perf_counter() - debut)
        assert reponse.status_code == 200, reponse.text

    durees.sort()
    index_p95 = max(0, int(len(durees) * 0.95) - 1)
    p95 = durees[index_p95]
    assert p95 < 1.5, f"p95 = {p95:.3f}s sur {len(durees)} requêtes, dépasse le seuil de 1,5 s"


def test_simulation_signale_configuration_non_geree_sans_faire_echouer_toute_la_reponse(
    client: TestClient,
) -> None:
    """Cas 09 et 12 : aucun descendant civil résolu pour l'un des deux (12), mais la fiscalité
    (assurance-vie, legs) reste calculable — `devolution` est `null`, `avertissement` porte le
    signal, la réponse reste 200 (voir `api/routers/simulation.py`, docstring de
    `poster_simulation`)."""
    reponse = client.post("/v1/simulation", json=_entree_brute("12-bel-enfant"))

    assert reponse.status_code == 200
    corps = reponse.json()
    assert corps["devolution"] is None
    assert corps["liquidation"] is None
    assert corps["avertissement"] is not None
    assert corps["fiscalite"]["total"] == "29043.60"
