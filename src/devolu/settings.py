"""Configuration unique du backend Dévolu.

Toute variable d'environnement transite par ce module — jamais de `os.environ` direct ailleurs
dans le dépôt. Préfixe obligatoire : `DEVOLU_`. Source : un fichier `.env` non versionné (voir
`.env.example`), ou de vraies variables d'environnement, qui prennent le pas sur le fichier.

Chaque champ sans valeur par défaut est obligatoire : son absence fait échouer le démarrage avec
une erreur Pydantic explicite (`ValidationError`), plutôt qu'un comportement implicite en aval.
C'est délibéré pour `millesime_referentiel` : figer le millésime appliqué est une décision de
déploiement, jamais une valeur par défaut qu'on oublie (cf. `.claude/TODO.md`, décision Q3).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration du backend, lue une fois au démarrage du processus."""

    model_config = SettingsConfigDict(
        env_prefix="DEVOLU_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
    )

    env: Literal["dev", "ci", "prod"] = "dev"

    # Millésime du référentiel appliqué par défaut quand une requête ne fixe pas `as_of`.
    # Volontairement sans valeur par défaut (cf. docstring du module).
    millesime_referentiel: str

    # Redis — checkpoints de conversation anonymes, TTL court (cf. décisions D2 et D5).
    redis_dsn: str = "redis://localhost:6379/0"
    checkpoint_ttl_seconds: int = 7200

    # Neo4j — source d'autorité du référentiel public, hors chemin de calcul (décision D2).
    # Non requis avant la phase P5 du POC : jusque-là, `adapters.memory.ReferentielSnapshot`
    # suffit à faire tourner l'intégralité du domaine.
    neo4j_uri: str | None = None
    neo4j_user: str | None = None
    neo4j_password: SecretStr | None = None

    # LLM — Google AI Studio, palier gratuit, appelé via LiteLLM. Non requis avant la phase P6
    # (élicitation, agent adverse). Les deux alias pointent le même modèle gratuit par défaut ;
    # les séparer ne coûte rien et prépare une bascule ultérieure vers un modèle payant "strong".
    llm_api_key: SecretStr | None = None
    llm_model_fast: str = "gemini/gemini-flash-latest"
    llm_model_strong: str = "gemini/gemini-flash-latest"
    # Cache disque persistant, clé `sha256(modèle + prompt)` (voir `adapters/llm/router.py`) : sert
    # la reproductibilité des réponses et la CI hors ligne, jamais une source de vérité — supprimer
    # ce dossier ne perd aucune donnée de cas, seulement des appels LLM à refaire.
    llm_cache_dir: str = ".cache/llm"


@lru_cache
def get_settings() -> Settings:
    """Point d'accès unique aux paramètres, mis en cache pour tout le cycle de vie du processus.

    Utiliser cette fonction (et non `Settings()` directement) partout où la configuration est
    nécessaire, pour garantir une lecture unique des variables d'environnement.
    """
    # `type: ignore[call-arg]` : pydantic-settings peuple les champs requis depuis l'environnement
    # ou le fichier `.env` à l'exécution ; mypy ne le sait pas statiquement et signale un faux
    # positif connu sur `BaseSettings()` appelé sans argument.
    return Settings()  # type: ignore[call-arg]
