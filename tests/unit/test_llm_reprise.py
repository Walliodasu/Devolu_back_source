"""Reprise du routeur LiteLLM sur le quota du palier gratuit : le délai imposé par le 429
(`retryDelay`) est respecté, borné, et une erreur non transitoire n'est jamais retentée."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from litellm.exceptions import AuthenticationError, RateLimitError

from devolu.adapters.llm import router as module_router
from devolu.adapters.llm.router import LiteLLMRouter
from devolu.settings import Settings

_QUOTA = '{"error": {"details": [{"@type": "RetryInfo", "retryDelay": "12s"}]}}'


def _reponse(texte: str) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=texte))])


def _routeur(tmp_path: Any) -> LiteLLMRouter:
    return LiteLLMRouter(
        Settings(millesime_referentiel="2026-09-15", llm_cache_dir=str(tmp_path))  # type: ignore[call-arg]
    )


def test_le_delai_impose_par_le_quota_est_respecte(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    appels: list[int] = []
    attentes: list[float] = []

    def completion(**_kwargs: Any) -> SimpleNamespace:
        appels.append(1)
        if len(appels) == 1:
            raise RateLimitError(message=_QUOTA, llm_provider="gemini", model="m")
        return _reponse("ok")

    monkeypatch.setattr(module_router.litellm, "completion", completion)
    monkeypatch.setattr(module_router.time, "sleep", attentes.append)

    assert _routeur(tmp_path).completion(alias="fast", prompt="p") == "ok"
    assert attentes == [13.0]  # 12 s imposées + 1 s de marge, plutôt que 1 s d'attente


def test_le_delai_impose_est_borne(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    attentes: list[float] = []

    def completion(**_kwargs: Any) -> SimpleNamespace:
        if not attentes:
            raise RateLimitError(message='"retryDelay": "600s"', llm_provider="gemini", model="m")
        return _reponse("ok")

    monkeypatch.setattr(module_router.litellm, "completion", completion)
    monkeypatch.setattr(module_router.time, "sleep", attentes.append)

    _routeur(tmp_path).completion(alias="fast", prompt="p")
    assert attentes == [60.0]


def test_une_erreur_d_authentification_n_est_jamais_retentee(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    attentes: list[float] = []

    def completion(**_kwargs: Any) -> SimpleNamespace:
        raise AuthenticationError(message="clé invalide", llm_provider="gemini", model="m")

    monkeypatch.setattr(module_router.litellm, "completion", completion)
    monkeypatch.setattr(module_router.time, "sleep", attentes.append)

    with pytest.raises(AuthenticationError):
        _routeur(tmp_path).completion(alias="fast", prompt="p")
    assert attentes == []
