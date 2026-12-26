"""Journalisation structurée, JSON, **sans contenu de cas**.

Le cahier des charges (§1.6, NFR « Confidentialité ») interdit de journaliser une valeur saisie
par l'utilisateur — un montant, un prénom, un lien de parenté. Cette contrainte n'est pas confiée
à la discipline de chaque appelant : `_filtrer_contenu_sensible` ne laisse passer qu'une liste
blanche de clés, quel que soit ce qu'un appel a tenté d'ajouter. Ajouter une clé à la liste
blanche est donc une décision explicite, relue en revue de code — jamais un effet de bord.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Mapping, MutableMapping
from typing import Any

import structlog

# Liste blanche des clés autorisées dans un événement de log. Toute autre clé est supprimée
# silencieusement, jamais laissée passer « juste cette fois ». À étendre lot par lot, jamais
# avec une clé qui pourrait porter un montant, un nom ou un identifiant de personne.
CLES_AUTORISEES: frozenset[str] = frozenset(
    {
        "event",
        "level",
        "timestamp",
        "logger",
        "env",
        "chemin",
        "methode",
        "statut_code",
        "duree_ms",
        "type_exception",
        "session_id",
        "trace_id",
        "millesime_referentiel",
        "nb_lignes_calcul",
        "nb_cas",
        "nb_reussis",
        # Erreurs du site : valeurs fermées par `api.schemas.journal`, jamais du texte libre.
        "page",
        "version_site",
        "fichier_js",
        "ligne_js",
        "colonne_js",
    }
)


def _filtrer_contenu_sensible(
    _logger: Any, _nom_methode: str, event_dict: MutableMapping[str, Any]
) -> Mapping[str, Any]:
    return {cle: valeur for cle, valeur in event_dict.items() if cle in CLES_AUTORISEES}


def configurer_logging(env: str) -> None:
    """À appeler une fois, au démarrage du processus (`create_app`)."""
    # WARNING : ce réglage ne concerne que les bibliothèques, qui n'appliquent pas la liste blanche
    # ci-dessus (celle de DynamoDB décrit chaque écriture au niveau INFO). Les événements de
    # l'application passent par structlog, plus bas, et restent au niveau INFO.
    logging.basicConfig(stream=sys.stdout, level=logging.WARNING, format="%(message)s")

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _filtrer_contenu_sensible,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    structlog.get_logger(__name__).info("logging_configure", env=env)
