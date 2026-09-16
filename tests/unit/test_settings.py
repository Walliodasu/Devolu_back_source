"""`Settings` échoue proprement quand une variable obligatoire est absente (cf. CLAUDE.md,
« Aucun os.environ direct », et .claude/TODO.md, décision Q3)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsError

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


def test_cors_origins_vaut_le_serveur_de_dev_angular_par_defaut(
    settings_test: Settings,
) -> None:
    """`ng serve` écoute sur le port 4200 par défaut (voir `.claude/TODO.md`, lot F) : la valeur
    par défaut doit fonctionner sans `.env` local pour un premier essai du front."""
    assert settings_test.cors_origins == ["http://localhost:4200"]


def test_cors_origins_est_lu_depuis_la_variable_denvironnement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`cors_origins` n'est pas une valeur figée dans le code : une origine de production doit
    pouvoir être ajoutée via `DEVOLU_CORS_ORIGINS` (liste JSON) sans toucher `settings.py` — c'est
    ce que `.env.example` documente. Le prouver en lisant réellement la variable d'environnement,
    pas en instanciant `Settings(cors_origins=...)` qui ne vérifierait que le typage du champ."""
    monkeypatch.setenv(
        "DEVOLU_CORS_ORIGINS", '["https://devolu.app", "https://staging.devolu.app"]'
    )

    settings = Settings(_env_file=None, millesime_referentiel="2026-09-15")  # type: ignore[call-arg]

    assert settings.cors_origins == ["https://devolu.app", "https://staging.devolu.app"]


def test_cors_origins_rejette_une_valeur_non_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """Une `DEVOLU_CORS_ORIGINS` malformée (oubli des crochets JSON, ex. une simple chaîne) doit
    échouer au démarrage plutôt que de désactiver silencieusement le filtrage CORS. `pydantic-
    settings` lève `SettingsError` (pas `pydantic.ValidationError`) quand le JSON d'un champ
    complexe (ici `list[str]`) ne parse même pas — constaté en le vérifiant réellement plutôt qu'en
    supposant le même type d'erreur que pour une valeur absente (voir les tests ci-dessus)."""
    monkeypatch.setenv("DEVOLU_CORS_ORIGINS", "http://localhost:4200")

    with pytest.raises(SettingsError):
        Settings(_env_file=None, millesime_referentiel="2026-09-15")  # type: ignore[call-arg]
