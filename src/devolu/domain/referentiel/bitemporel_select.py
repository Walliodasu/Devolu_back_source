"""Sélection bitemporelle — le mécanisme central derrière toute lecture datée du référentiel
(décision D9). Pur, sans I/O : indépendant de la façon dont les versions candidates ont été
obtenues (YAML en mémoire aujourd'hui, Neo4j à partir de la phase P5), donc partagé par les deux
adaptateurs plutôt que réimplémenté séparément dans chacun.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from devolu.domain.values import Bitemporel


class PorteBitemporel(Protocol):
    # Déclaré en propriété (lecture seule) plutôt qu'en attribut nu : les modèles du référentiel
    # sont tous des `@dataclass(frozen=True)`, qui n'offrent pas d'écriture — un attribut nu dans
    # le Protocol exigerait aussi la conformité en écriture et rejetterait tout type figé.
    @property
    def bitemporel(self) -> Bitemporel: ...


def visible[T: PorteBitemporel](candidats: Sequence[T], as_of: date) -> T | None:
    """Le premier candidat visible à `as_of` parmi une liste de versions datées d'une même règle.

    Ne présuppose aucun tri préalable de `candidats` (`visible_a` filtre indépendamment chaque
    candidat) et retourne le premier trouvé dans l'ordre fourni — les listes construites depuis
    `referentiel/*.yaml` ne contiennent en pratique qu'une version par valeur au millésime actuel,
    donc l'ordre n'a pas encore d'effet observable ; il en aura un dès qu'une seconde version
    datée sera chargée (une réforme, par exemple)."""
    for candidat in candidats:
        if candidat.bitemporel.visible_a(as_of):
            return candidat
    return None
