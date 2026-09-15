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
class LienPacs:
    """Un partenariat civil de solidarité (PACS). Distinct de `LienConjoint` : le partenaire de
    PACS est totalement exonéré de droits de succession (CGI art. 796-0 bis) mais **n'est pas
    héritier ab intestat** — piège classique que `domain.resolvers.r1_devolution` doit
    explicitement ne jamais confondre avec `LienConjoint` (voir .claude/TODO.md, L4)."""

    partenaire_a: Ref
    partenaire_b: Ref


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


@dataclass(frozen=True, slots=True)
class Legs:
    """Un legs testamentaire — une transmission hors dévolution ab intestat (ex. au bel-enfant du
    cas 12). La rédaction de l'acte lui-même est hors périmètre (CDC §1.5, monopole du notaire) :
    ce type ne représente que le montant déjà consenti, saisi par l'utilisateur, jamais rédigé par
    le produit."""

    consenti_par: Ref
    consenti_a: Ref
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
    liens_pacs: tuple[LienPacs, ...] = ()
    biens: tuple[Bien, ...] = ()
    donations: tuple[Donation, ...] = ()
    legs: tuple[Legs, ...] = ()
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

    def conjoint_de(self, ref: Ref) -> LienConjoint | None:
        """Le lien matrimonial de `ref`, s'il existe. `None` si `ref` n'a ni époux ni épouse dans
        ce cas — jamais confondu avec un partenariat de PACS (voir `LienPacs`)."""
        for lien in self.liens_conjoint:
            if ref in (lien.epoux_a, lien.epoux_b):
                return lien
        return None

    def partenaire_pacs_de(self, ref: Ref) -> Ref | None:
        """La référence du partenaire de PACS de `ref`, s'il existe. Le partenaire de PACS n'est
        jamais héritier ab intestat (voir `LienPacs`) : cet accesseur sert la fiscalité (R3,
        phase P5), pas la dévolution."""
        for lien in self.liens_pacs:
            if ref == lien.partenaire_a:
                return lien.partenaire_b
            if ref == lien.partenaire_b:
                return lien.partenaire_a
        return None
