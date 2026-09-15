"""Le graphe familial d'un cas — construit en mémoire, jamais persisté (décision D1, ADR-001).

Aucun champ `alias`/`prenom` (décision D5, ADR-005) : seule une référence opaque (`ref`) identifie
chaque personne. `FamilyGraph` est immuable ; ses index (`enfants_de`, `parents_de`) sont calculés
paresseusement et mis en cache, pour que les traversées de `domain.case.traversals` n'aient jamais
à reparcourir la liste des arêtes en `O(n)` à chaque appel.
"""

from __future__ import annotations

import types
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import cached_property
from typing import Literal

from devolu.domain.values import Ref

RegimeMatrimonial = Literal["communaute_reduite_acquets", "separation_de_biens"]
RoleDemembrement = Literal["usufruitier", "nu_proprietaire", "pleine_propriete"]
ProprieteOuCommun = Literal["propre", "commun"]


@dataclass(frozen=True, slots=True)
class Personne:
    ref: Ref
    vivant: bool
    date_naissance: date | None = None
    handicap: bool = False


@dataclass(frozen=True, slots=True)
class LienEnfant:
    enfant: Ref
    parent: Ref


@dataclass(frozen=True, slots=True)
class LienConjoint:
    epoux_a: Ref
    epoux_b: Ref
    regime: RegimeMatrimonial


@dataclass(frozen=True, slots=True)
class Demembrement:
    role_defunt: RoleDemembrement
    # L'autre partie du démembrement, si ce n'est pas le défunt lui-même : un tiers usufruitier
    # n'est pas nécessairement un héritier de cette succession (voir eval/cases/10-*.md).
    tiers_ref: Ref | None = None
    age_usufruitier: int | None = None


@dataclass(frozen=True, slots=True)
class Bien:
    ref: Ref
    proprietaire: Ref
    valeur_pleine_propriete: Decimal
    propre_ou_commun: ProprieteOuCommun = "propre"
    demembrement: Demembrement | None = None


@dataclass(frozen=True, slots=True)
class Prime:
    ref: Ref
    montant: Decimal
    date_versement: date
    age_souscripteur_au_versement: int


@dataclass(frozen=True, slots=True)
class Contrat:
    ref: Ref
    souscripteur: Ref
    primes: tuple[Prime, ...]
    beneficiaires: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class Donation:
    ref: Ref
    consentie_par: Ref
    consentie_a: Ref
    date: date
    montant: Decimal


@dataclass(frozen=True)
class FamilyGraph:
    """Le graphe familial complet d'un cas. Immuable — toute méthode qui en dériverait une
    variante (phase P6, exploration de scénarios) doit en construire un nouvel exemplaire, jamais
    muter celui-ci.

    Note d'implémentation : cette classe n'utilise volontairement pas `slots=True` (à la
    différence des autres types de ce module), pour que `enfants_de`/`parents_de` puissent être
    des `functools.cached_property` — un attribut mis en cache au premier accès nécessite un
    `__dict__` d'instance, incompatible avec `slots`.
    """

    personnes: Mapping[Ref, Personne]
    liens_enfant: tuple[LienEnfant, ...] = ()
    liens_conjoint: tuple[LienConjoint, ...] = ()
    biens: tuple[Bien, ...] = ()
    donations: tuple[Donation, ...] = ()
    contrats: tuple[Contrat, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "personnes", types.MappingProxyType(dict(self.personnes)))

    @cached_property
    def enfants_de(self) -> Mapping[Ref, tuple[Ref, ...]]:
        index: dict[Ref, list[Ref]] = {ref: [] for ref in self.personnes}
        for lien in self.liens_enfant:
            index.setdefault(lien.parent, []).append(lien.enfant)
        return types.MappingProxyType({k: tuple(v) for k, v in index.items()})

    @cached_property
    def parents_de(self) -> Mapping[Ref, tuple[Ref, ...]]:
        index: dict[Ref, list[Ref]] = {ref: [] for ref in self.personnes}
        for lien in self.liens_enfant:
            index.setdefault(lien.enfant, []).append(lien.parent)
        return types.MappingProxyType({k: tuple(v) for k, v in index.items()})

    def personne(self, ref: Ref) -> Personne:
        return self.personnes[ref]

    def vivant(self, ref: Ref) -> bool:
        return self.personnes[ref].vivant
