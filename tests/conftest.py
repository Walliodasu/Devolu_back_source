"""Fixtures partagées par toute la suite de tests.

`settings_test` fournit une configuration valide sans dépendre d'un `.env` local : c'est ce qui
permet à `poe check` de tourner sur une machine qui n'a pas encore de fichier `.env` (CI comprise).
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from devolu.settings import Settings


@pytest.fixture
def settings_test() -> Settings:
    """Configuration minimale valide, construite sans lire l'environnement ni un `.env`."""
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )


@pytest.fixture(autouse=True)
def _isole_environnement(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Empêche un `.env` local ou des variables d'environnement réelles de fuiter dans les tests.

    Sans cela, un test qui vérifie un comportement par défaut pourrait passer ou échouer selon la
    machine sur laquelle il tourne — en particulier `DEVOLU_MILLESIME_REFERENTIEL`, requis.
    """
    for cle in list(os.environ):
        if cle.startswith("DEVOLU_"):
            monkeypatch.delenv(cle, raising=False)
    yield
