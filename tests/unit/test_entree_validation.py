"""Bornes du schéma d'entrée : ce qui était accepté puis calculé en silence (valeur négative, âge
absurde) ou plantait en 500 (naissance après le décès) est refusé en 422 dès la frontière HTTP."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from devolu.api.schemas.conversation import ConversationRequest
from devolu.api.schemas.entree import SimulationRequest


def _cas(**modifs: Any) -> dict[str, Any]:
    cas: dict[str, Any] = {
        "defunt": "paul",
        "as_of": "2026-09-15",
        "famille": {
            "personnes": [
                {"ref": "paul", "vivant": False},
                {"ref": "alice", "vivant": True, "date_naissance": "1990-01-01"},
            ],
            "liens_enfant": [{"enfant": "alice", "parent": "paul"}],
        },
        "biens": [{"ref": "b1", "proprietaire": "paul", "valeur_pleine_propriete": "100000"}],
    }
    cas.update(modifs)
    return cas


def test_cas_valide_accepte() -> None:
    SimulationRequest.model_validate(_cas())
    ConversationRequest.model_validate(_cas())


@pytest.mark.parametrize("valeur", ["-5000", "NaN", "Infinity"])
def test_valeur_de_bien_negative_ou_non_finie_refusee(valeur: str) -> None:
    biens = [{"ref": "b1", "proprietaire": "paul", "valeur_pleine_propriete": valeur}]
    with pytest.raises(ValidationError):
        SimulationRequest.model_validate(_cas(biens=biens))


@pytest.mark.parametrize("age", [-3, 150])
def test_age_usufruitier_hors_bornes_refuse(age: int) -> None:
    biens = [
        {
            "ref": "b1",
            "proprietaire": "paul",
            "valeur_pleine_propriete": "100000",
            "demembrement": {"role_defunt": "nu_proprietaire", "age_usufruitier": age},
        }
    ]
    with pytest.raises(ValidationError):
        SimulationRequest.model_validate(_cas(biens=biens))


@pytest.mark.parametrize("modele", [SimulationRequest, ConversationRequest])
def test_naissance_posterieure_au_deces_refusee(modele: Any) -> None:
    cas = _cas()
    cas["famille"]["personnes"][1]["date_naissance"] = "2030-01-01"
    with pytest.raises(ValidationError, match="postérieure à la date du décès"):
        modele.model_validate(cas)


def test_naissance_le_jour_du_deces_acceptee() -> None:
    cas = _cas()
    cas["famille"]["personnes"][1]["date_naissance"] = date(2026, 9, 15).isoformat()
    SimulationRequest.model_validate(cas)
