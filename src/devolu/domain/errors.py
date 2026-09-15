"""Hiérarchie des erreurs de domaine.

Chaque exception ici formalise un cas que le cahier des charges demande de **signaler, jamais
approximer** plutôt que d'absorber silencieusement (NFR « aveu d'ignorance »). À partir de la
phase P4/P5, `api/errors.py` mappera chacune vers un `ProblemDetail` RFC 9457 dédié — aucune
n'est encore levée par du code réel avant P2, mais leur forme est fixée ici pour que tous les
modules du domaine s'y réfèrent de façon cohérente.
"""

from __future__ import annotations


class DomainError(Exception):
    """Racine commune de toutes les erreurs de domaine."""


class ConfigurationNonGeree(DomainError):
    """Une configuration familiale ou patrimoniale que le moteur ne sait pas traiter.

    Exemple : une représentation qui dépasse la profondeur maximale gérée, ou un ordre
    d'héritiers (2 à 4) hors du périmètre du POC (voir `.claude/TODO.md`, §0 ter).
    """


class ReferentielIncomplet(DomainError):
    """Une règle, un abattement ou un barème attendu est absent du référentiel pour la date
    demandée — jamais remplacé par une valeur par défaut silencieuse."""


class ReferentielAmbigu(DomainError):
    """Plus d'une version d'une même règle est visible à la même date — typiquement un `valid_to`
    oublié sur l'ancienne version lors de l'ajout d'une réforme. Trouvé par la vérification
    indépendante de la phase P3 : sans cette erreur, le référentiel retournait silencieusement le
    premier candidat trouvé dans l'ordre du fichier YAML plutôt que de signaler le chevauchement."""


class RepartitionIncoherente(DomainError):
    """La somme des quotes-parts d'une répartition ne vaut pas exactement 1 (décision D4,
    ADR-004)."""


class ExpressionInterdite(DomainError):
    """Une expression passée à `domain.expr.evaluer` contient une construction hors de la liste
    blanche autorisée."""


class FaitManquant(DomainError):
    """Un fait nécessaire au calcul est absent du cas — matérialise un `MissingFact` que
    l'agent d'élicitation (décision D8, phase P6) devra transformer en question."""
