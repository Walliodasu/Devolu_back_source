"""`Settings` échoue proprement quand une variable obligatoire est absente (cf. CLAUDE.md,
« Aucun os.environ direct », et .claude/TODO.md, décision Q3)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from devolu.settings import Settings


def test_echoue_si_millesime_referentiel_absent() -> None:
    """`millesime_referentiel` n'a volontairement aucune valeur par défaut (voir settings.py)."""
    with pytest.raises(ValidationError) as excinfo:
        Settings(_env_file=None)  # type: ignore[call-arg]  # bypasse tout .env local

    erreurs = excinfo.value.errors()
    assert any(e["loc"] == ("millesime_referentiel",) for e in erreurs)


def test_reussit_quand_le_millesime_est_fourni() -> None:
    settings = Settings(_env_file=None, millesime_referentiel="2026-09-15")  # type: ignore[call-arg]
    assert settings.millesime_referentiel == "2026-09-15"
    assert settings.env == "dev"  # valeur par défaut


def test_rejette_une_variable_inconnue() -> None:
    """`extra="forbid"` : une variable mal nommée (typo) ne doit jamais passer silencieusement."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            millesime_referentiel="2026-09-15",
            variable_qui_nexiste_pas="x",  # type: ignore[call-arg]
        )


def test_neo4j_et_llm_sont_optionnels_pour_le_poc(settings_test: Settings) -> None:
    """Ni Neo4j (phase P5) ni le LLM (phase P6) ne sont requis pour démarrer le POC en P0."""
    assert settings_test.neo4j_uri is None
    assert settings_test.llm_api_key is None
