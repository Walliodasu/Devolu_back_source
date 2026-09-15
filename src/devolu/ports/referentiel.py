"""Port du référentiel — décision D2, D3.

Le domaine (les résolveurs, à partir de la phase P4) ne connaît que ce `Protocol`, jamais
directement le YAML ni Neo4j. Deux implémentations existeront : `adapters.memory.snapshot`
(phase P3, la référence) et `adapters.neo4j` (phase P5, la même interface). Une suite de tests de
contrat unique (phase P5) les valide toutes les deux — c'est ce qui permet au domaine de se
développer et de se tester sans jamais démarrer Neo4j.

**Toute méthode retourne, avec sa valeur, la référence d'article qui la fonde** (via le champ
`article_code` porté par chaque type du référentiel) — sinon la NFR d'explicabilité se joue en
aval, dans les résolveurs, et elle s'y perd.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from fractions import Fraction
from typing import Protocol

from devolu.domain.referentiel.models import (
    Abattement,
    Bareme,
    BaremeReserve,
    BaremeUsufruit,
    Citation,
    Condition,
    Exoneration,
    RegimeMatrimonial,
    RegleArrondi,
)


class ReferentielReader(Protocol):
    def abattement(self, lien_parente: str, as_of: date) -> Abattement | None:
        """L'abattement applicable à ce lien de parenté (ou ce code dédié, ex.
        `"assurance_vie_990i"`) à la date `as_of`. `None` s'il n'en existe aucun — jamais un
        abattement nul substitué silencieusement."""
        ...

    def bareme(self, lien_parente: str, as_of: date) -> Bareme:
        """Le barème progressif applicable à ce lien de parenté à la date `as_of`."""
        ...

    def bareme_usufruit(self, as_of: date) -> BaremeUsufruit:
        """Le barème de l'usufruit (CGI art. 669) en vigueur à la date `as_of`."""
        ...

    def quotite_usufruit(self, age_usufruitier: int, as_of: date) -> Fraction:
        """La quotité d'usufruit (fraction exacte, décision D4) pour un usufruitier de cet âge
        révolu (ADR-014), à la date `as_of`. La nue-propriété est son complément
        (`Fraction(1) - quotite_usufruit(...)`), jamais une donnée séparée."""
        ...

    def bareme_reserve(self, as_of: date) -> BaremeReserve:
        """Le barème de la réserve héréditaire (C. civ. art. 913) en vigueur à la date `as_of` —
        avec son `article_code`, comme `bareme_usufruit`. Sans cette méthode, un appelant qui a
        besoin de citer l'art. 913 en même temps que la fraction de réserve (`reserve()`
        ci-dessous) n'avait aucun moyen de le faire via le port : trouvé par la vérification
        indépendante de la phase P3, alors que le modèle `BaremeReserve` existait déjà."""
        ...

    def reserve(self, nb_enfants: int, as_of: date) -> Fraction:
        """La réserve héréditaire (C. civ. art. 913) pour ce nombre d'enfants, à la date
        `as_of`. La quotité disponible est son complément."""
        ...

    def regime(self, code: str, as_of: date) -> RegimeMatrimonial:
        """Le régime matrimonial identifié par `code` (ex. `"communaute_reduite_acquets"`)."""
        ...

    def exoneration(self, lien_parente: str, as_of: date) -> Exoneration | None:
        """L'exonération totale applicable à ce lien de parenté (conjoint, partenaire de PACS),
        `None` s'il n'y en a pas."""
        ...

    def conditions(self, code: str, as_of: date) -> list[Condition]:
        """Les conditions évaluables (`domain.expr.evaluer`) attachées à cet abattement. Liste
        vide au millésime 2026-09-15 : aucune condition n'est chargée (voir ADR-015 — le
        référentiel ne reflète que le droit positif vérifié)."""
        ...

    def regle_arrondi(self, portee: str, as_of: date) -> RegleArrondi:
        """La règle d'arrondi (décision D10) applicable à cette portée (ex.
        `"droits_succession"`), à la date `as_of`."""
        ...

    def citations(self, article_codes: Sequence[str]) -> list[Citation]:
        """Les citations (extrait + URL Légifrance) des articles demandés."""
        ...

    def millesime(self) -> str:
        """Le millésime du référentiel chargé (ex. `"2026-09-15"`), affiché à l'écran (NFR
        Fraîcheur, CDC §1.8) et renvoyé dans chaque réponse de calcul (phase P5)."""
        ...
