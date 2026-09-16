"""Valeurs et invariants du domaine — aucun I/O, aucune dépendance à Neo4j, Redis ou un SDK LLM.

Toute quantité qui représente une part d'héritage est une fraction exacte (décision D4,
ADR-004) : `Decimal` n'apparaît qu'au passage à l'euro, jamais avant. Un montant en euros ne doit
jamais être un flottant — voir `tests/security/test_pas_de_float.py`, qui fait échouer la CI si un
appel de conversion ou une annotation de ce type apparaît dans `domain/`.

L'arrondi des montants n'est volontairement pas défini ici : c'est une règle fiscale datée
(`RegleArrondi`, décision D10), pas une convention technique — elle arrive avec le référentiel en
phase P3, pas en dur dans ce module.
"""

from __future__ import annotations

import types
from collections.abc import ItemsView, Iterator, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

from devolu.domain.errors import RepartitionIncoherente

Ref = str

# Convention d'opacité d'une `Ref` (décision D5, ADR-005) : minuscules, chiffres, underscore,
# jamais d'espace ni de majuscule — un prénom ou un nom composé ("Jean", "Marie-Louise") ne peut
# pas s'y conformer par construction. Source de vérité unique, partagée par
# `adapters.llm.guards` (garde-fou de prompt, dernière haie avant un appel LLM) et
# `api.schemas.entree` (validation à la frontière HTTP, décision prise en vérification
# indépendante de P6) : avant ce correctif, seule `guards.py` connaissait ce motif, et rien
# n'empêchait un `ref` nominatif d'entrer par l'API elle-même — `LigneCalcul.libelle`
# (`domain/resolvers/*.py`) l'aurait alors embarqué tel quel jusqu'au prompt non gardé
# d'`agents/nodes/redactor.py` (qui se dispense volontairement de `valider_valeurs`, au motif
# qu'une `LigneCalcul` ne contiendrait jamais un champ saisi librement par l'utilisateur — faux
# tant que `ref` lui-même n'était pas contraint).
REF_PATTERN = r"^[a-z][a-z0-9_]*$"

QuotePart = Fraction
Argent = Decimal


@dataclass(frozen=True, slots=True)
class RepartitionQuotesParts:
    """Une répartition de parts entre héritiers dont la somme vaut **exactement** 1.

    L'invariant est vérifié à la construction, pas après coup dans un test séparé : toute
    tentative de construire une répartition dont la somme ne vaut pas 1 lève
    `RepartitionIncoherente` immédiatement — l'invariant est dans le type.
    """

    parts: Mapping[Ref, QuotePart]

    def __post_init__(self) -> None:
        parts_figees = types.MappingProxyType(dict(self.parts))
        object.__setattr__(self, "parts", parts_figees)

        total = sum(parts_figees.values(), start=Fraction(0))
        if total != Fraction(1):
            raise RepartitionIncoherente(
                f"la somme des quotes-parts vaut {total}, pas 1 : {dict(parts_figees)}"
            )

    def __getitem__(self, ref: Ref) -> QuotePart:
        return self.parts[ref]

    def __iter__(self) -> Iterator[Ref]:
        return iter(self.parts)

    def __len__(self) -> int:
        return len(self.parts)

    def items(self) -> ItemsView[Ref, QuotePart]:
        return self.parts.items()

    def refs(self) -> frozenset[Ref]:
        return frozenset(self.parts)


@dataclass(frozen=True, slots=True)
class Periode:
    """Intervalle semi-ouvert `[debut, fin)`. `fin=None` signifie une période ouverte vers
    l'avenir (une règle toujours en vigueur, par exemple)."""

    debut: date
    fin: date | None = None

    def __post_init__(self) -> None:
        if self.fin is not None and self.fin <= self.debut:
            raise ValueError(f"période incohérente : fin ({self.fin}) <= début ({self.debut})")

    def contient(self, d: date) -> bool:
        if d < self.debut:
            return False
        return not (self.fin is not None and d >= self.fin)

    def chevauche(self, autre: Periode) -> bool:
        fin_propre = self.fin or date.max
        fin_autre = autre.fin or date.max
        return self.debut < fin_autre and autre.debut < fin_propre

    def intersection(self, autre: Periode) -> Periode | None:
        if not self.chevauche(autre):
            return None
        debut = max(self.debut, autre.debut)
        fin_propre = self.fin or date.max
        fin_autre = autre.fin or date.max
        fin = min(fin_propre, fin_autre)
        return Periode(debut=debut, fin=None if fin == date.max else fin)


@dataclass(frozen=True, slots=True)
class Bitemporel:
    """Les deux axes temporels du référentiel (décision D9) : `valid_from`/`valid_to` — quand la
    règle s'applique en droit — et `recorded_at` — quand le référentiel l'a connue.

    Toute lecture du référentiel doit passer par `visible_a` (voir `ports.ReferentielReader`,
    phase P3) : c'est ce qui permet de rejouer une simulation d'hier à l'identique après une
    réforme, plutôt que de laisser le résultat changer silencieusement selon la date d'exécution.
    """

    valid_from: date
    valid_to: date | None
    recorded_at: datetime

    def visible_a(self, as_of: date, known_as_of: datetime | None = None) -> bool:
        if as_of < self.valid_from:
            return False
        if self.valid_to is not None and as_of >= self.valid_to:
            return False
        return not (known_as_of is not None and self.recorded_at > known_as_of)


def age_revolu(naissance: date, a: date) -> int:
    """Âge en années révolues à la date `a`.

    Une personne a *n* ans révolus **le jour même** de son n-ième anniversaire (voir ADR-014 :
    le barème de l'usufruit, CGI art. 669, utilise cette sémantique, vérifiée sur Légifrance —
    pas « l'âge qu'elle avait la veille »).
    """
    if a < naissance:
        raise ValueError("la date de référence est antérieure à la naissance")

    try:
        anniversaire_cette_annee = date(a.year, naissance.month, naissance.day)
    except ValueError:
        # 29 février tombant sur une année non bissextile : l'anniversaire est réputé au 28.
        anniversaire_cette_annee = date(a.year, 2, 28)

    annees = a.year - naissance.year
    if a < anniversaire_cette_annee:
        annees -= 1
    return annees
