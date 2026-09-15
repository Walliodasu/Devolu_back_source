"""Dépendances FastAPI (`Depends(...)`) — le seul endroit où les routeurs obtiennent un
`ReferentielReader` ou l'horloge courante, pour que les tests puissent les substituer via
`app.dependency_overrides` sans toucher aux routeurs eux-mêmes.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from functools import lru_cache

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.ports.referentiel import ReferentielReader


@lru_cache
def _snapshot() -> ReferentielSnapshot:
    """Un seul chargement du référentiel pour la durée du processus (décision D2) : le YAML ne
    change qu'au redémarrage, jamais en cours de service."""
    return ReferentielSnapshot()


def get_referentiel() -> ReferentielReader:
    return _snapshot()


def get_clock() -> date:
    """La date du jour, utilisée quand un cas ne fixe pas `as_of` — actuellement chaque requête le
    fixe explicitement (voir `api.schemas.entree.SimulationRequest.as_of`), donc cette dépendance
    ne sert encore à rien côté routeurs ; elle existe pour que les tests puissent geler la date
    sans monkeypatcher `datetime` directement."""
    return datetime.now(UTC).date()
