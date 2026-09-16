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
    """Un fait nécessaire au calcul est absent du cas — matérialise un `MissingFact` (décision D8,
    ADR-008) : ce n'est jamais une liste de questions rédigée a priori qui la lève, mais le
    résolveur lui-même, exactement au point où il atteint une règle réclamant ce fait. L'agent
    d'élicitation (phase P6, `agents/nodes/elicitor.py`) l'intercepte pour formuler une question ;
    le LLM ne fait que la mettre en mots, jamais que décider quel fait manque.

    `code` identifie le fait de façon stable (ex. `"age_usufruitier"`), pour que l'élicitor sache
    quel gabarit de question appliquer sans reparser `message`. `ref` porte la référence opaque de
    la personne ou du bien concerné, jamais un prénom (décision D5) : elle ne quitte donc jamais
    la promesse « aucune donnée nominative dans les prompts ». Typé `str` et non `values.Ref` pour
    éviter un import circulaire (`values` importe déjà `errors` pour `RepartitionIncoherente`) —
    les deux désignent le même alias (`Ref = str`)."""

    def __init__(
        self, code: str, fondement_article: str, message: str, ref: str | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.fondement_article = fondement_article
        self.ref = ref
