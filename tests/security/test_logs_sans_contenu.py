"""Un log émis avec une valeur de cas (montant, prénom…) ne doit jamais la contenir.

C'est le test exigé par le cahier des charges (§1.6, « journalisation sans contenu »). Il ne
teste pas une discipline de développeur : il prouve que le filtre de `devolu.observability.logging`
retire la donnée quel que soit ce qu'un appelant a tenté de journaliser.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
import structlog

from devolu.observability.logging import configurer_logging


def test_un_montant_et_un_prenom_journalises_narrivent_pas_en_sortie(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configurer_logging("ci")
    capsys.readouterr()  # vide la sortie déjà produite par `configurer_logging` elle-même

    logger = structlog.get_logger("test")
    logger.info(
        "simulation_calculee",
        chemin="/v1/simulation",
        montant=123456,
        prenom="Alice",
        lien_parente="enfant",
    )

    sortie = capsys.readouterr().out

    assert "123456" not in sortie
    assert "Alice" not in sortie
    assert "montant" not in sortie
    assert "prenom" not in sortie
    assert "lien_parente" not in sortie

    derniere_ligne = json.loads(sortie.strip().splitlines()[-1])
    assert derniere_ligne["event"] == "simulation_calculee"
    assert derniere_ligne["chemin"] == "/v1/simulation"
    assert set(derniere_ligne) <= {"event", "level", "timestamp", "chemin"}


def test_les_cles_autorisees_traversent_le_filtre(capsys: pytest.CaptureFixture[str]) -> None:
    configurer_logging("ci")
    capsys.readouterr()

    logger = structlog.get_logger("test")
    logger.info("readyz_appele", statut_code=200, duree_ms=12, session_id="abc123")

    derniere_ligne = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert derniere_ligne["statut_code"] == 200
    assert derniere_ligne["duree_ms"] == 12
    assert derniere_ligne["session_id"] == "abc123"


def test_le_bavardage_des_bibliotheques_n_atteint_pas_les_journaux() -> None:
    """Les bibliothèques n'appliquent pas la liste blanche. Constaté sur l'image de production :
    `langgraph_checkpoint_aws` journalisait chaque écriture DynamoDB, soit des centaines de lignes
    par conversation. Processus séparé, car pytest installe ses propres gestionnaires de log."""
    code = (
        "import logging; from devolu.observability.logging import configurer_logging;"
        "configurer_logging('ci');"
        "logging.getLogger('une_bibliotheque').info('contenu-de-cas');"
        "logging.getLogger('une_bibliotheque').warning('panne')"
    )
    resultat = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)

    assert resultat.returncode == 0, resultat.stderr
    assert "contenu-de-cas" not in resultat.stdout + resultat.stderr
    assert "panne" in resultat.stdout
