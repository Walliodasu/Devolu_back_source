"""Sélection bitemporelle — le mécanisme central derrière toute lecture datée du référentiel
(décision D9). Pur, sans I/O : indépendant de la façon dont les versions candidates ont été
obtenues (YAML en mémoire aujourd'hui, Neo4j à partir de la phase P5), donc partagé par les deux
adaptateurs plutôt que réimplémenté séparément dans chacun.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from devolu.domain.errors import ReferentielAmbigu
from devolu.domain.values import Bitemporel


class PorteBitemporel(Protocol):
    # Déclaré en propriété (lecture seule) plutôt qu'en attribut nu : les modèles du référentiel
    # sont tous des `@dataclass(frozen=True)`, qui n'offrent pas d'écriture — un attribut nu dans
    # le Protocol exigerait aussi la conformité en écriture et rejetterait tout type figé.
    @property
    def bitemporel(self) -> Bitemporel: ...


def visible[T: PorteBitemporel](candidats: Sequence[T], as_of: date) -> T | None:
    """L'unique candidat visible à `as_of` parmi une liste de versions datées d'une même règle.

    Les versions réelles d'une règle ne se chevauchent jamais dans le temps : une réforme ferme
    l'ancienne version le jour même où la nouvelle s'ouvre. Si **plus d'un** candidat est visible
    à `as_of`, ce n'est donc jamais un cas légitime — c'est une saisie incohérente du référentiel
    (typiquement un `valid_to` oublié sur l'ancienne version) — et `ReferentielAmbigu` est levée
    plutôt que de retourner silencieusement le premier trouvé dans l'ordre de la liste (trouvé par
    la vérification indépendante de la phase P3 : c'était le comportement précédent, contraire à
    la NFR « signaler, jamais approximer »)."""
    trouves = [candidat for candidat in candidats if candidat.bitemporel.visible_a(as_of)]
    if len(trouves) > 1:
        raise ReferentielAmbigu(
            f"{len(trouves)} versions visibles simultanément au {as_of} : {trouves!r} — "
            "vérifier les `valid_from`/`valid_to` du référentiel"
        )
    return trouves[0] if trouves else None
