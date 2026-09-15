"""Modèles du référentiel — le droit applicable, public et partagé (décision D3, ADR-003).

Calqués sur l'ontologie du cahier des charges (§2.4), avec les extensions rendues nécessaires par
la vérification juridique de la phase P1 (assurance-vie : deux régimes distincts, pas un seul ;
réserve héréditaire : un barème par nombre d'enfants, pas un champ isolé). Tous portent un
`Bitemporel` : toute lecture doit passer par `Bitemporel.visible_a` (décision D9) — c'est le port
`ReferentielReader` (adapters/memory/snapshot.py) qui l'applique, jamais un appelant directement.

Comme le reste de `domain/`, ce module est pur : aucune dépendance à YAML, Neo4j ou Pydantic. Le
chargement depuis `referentiel/*.yaml` est le travail de l'adaptateur, pas du modèle.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from devolu.domain.values import Bitemporel

Corpus = Literal["CGI", "code_civil"]
ModeArrondi = Literal["half_up", "half_even", "down", "up"]


@dataclass(frozen=True, slots=True)
class Citation:
    """Un extrait littéral d'un article, avec son lien vers Légifrance — ce que l'écran
    d'explication (UC-04) affiche en cliquant sur une référence d'article."""

    article_code: str
    extrait: str
    ancre: str
    url: str


@dataclass(frozen=True, slots=True)
class ArticleLoi:
    code: str  # ex. "CGI-777"
    corpus: Corpus
    numero: str  # ex. "777", "751", "913-1"
    libelle: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class LienParente:
    code: str  # ex. "enfant", "conjoint", "frere_soeur", "neveu_niece", "autre"
    libelle: str
    degre: int | None  # None si sans objet (le conjoint n'a pas de "degré" au sens art. 741 s.)
    ordre: int | None  # ordre C. civ. art. 734 ; None si sans objet (conjoint, assurance-vie)


PorteeAbattement = Literal["par_beneficiaire", "global"]


@dataclass(frozen=True, slots=True)
class Abattement:
    code: str
    libelle: str
    lien_parente: str  # code d'un LienParente, ou un code dédié (ex. "assurance_vie_990i")
    montant: Decimal
    # "par_beneficiaire" (le cas général, et l'art. 990 I) : chaque bénéficiaire en dispose en
    # entier. "global" (art. 757 B) : un seul montant, partagé au prorata entre tous les
    # bénéficiaires de tous les contrats du même assuré — une différence structurelle entre les
    # deux régimes de l'assurance-vie, pas un détail d'application (voir
    # docs/referentiel-articles.md).
    portee: PorteeAbattement
    renouvelable_ans: int | None  # 15 pour la ligne directe (art. 784) ; None sinon
    cumulable_avec: tuple[str, ...]  # codes d'autres Abattement cumulables (ex. handicap)
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class TrancheBareme:
    borne_inf: Decimal
    borne_sup: Decimal | None  # None = dernière tranche, ouverte
    taux: Decimal
    rang: int


@dataclass(frozen=True, slots=True)
class Bareme:
    code: str
    lien_parente: str
    tranches: tuple[TrancheBareme, ...]
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class PalierUsufruit:
    age_max_exclu: int | None  # None = dernier palier, ouvert (91 ans et plus)
    pct_usufruit: Fraction


@dataclass(frozen=True, slots=True)
class BaremeUsufruit:
    code: str
    paliers: tuple[PalierUsufruit, ...]  # triés par age_max_exclu croissant, dernier = None
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class PalierReserve:
    """Une ligne du barème de la réserve héréditaire (C. civ. art. 913) : au-delà de
    `nb_enfants_min`, la réserve vaut `quotite_reserve` du patrimoine — la quotité disponible en
    est le complément (`1 - quotite_reserve`), jamais recalculée séparément ni codée en dur."""

    nb_enfants_min: int
    quotite_reserve: Fraction


@dataclass(frozen=True, slots=True)
class BaremeReserve:
    code: str
    paliers: tuple[PalierReserve, ...]  # triés par nb_enfants_min croissant
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class RegimeMatrimonial:
    code: str
    libelle: str
    # Part du bien commun qui appartient déjà au conjoint et sort de la succession : 1/2 pour la
    # communauté réduite aux acquêts, 0 pour la séparation de biens (rien n'est commun).
    quote_part_commune: Fraction
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class Exoneration:
    code: str
    libelle: str
    lien_parente: str  # ex. "conjoint", "partenaire_pacs"
    article_code: str
    bitemporel: Bitemporel


@dataclass(frozen=True, slots=True)
class Condition:
    """Une condition évaluable par `domain.expr.evaluer` (ex. durée de prise en charge d'un
    bel-enfant). Aucune instance n'est chargée au millésime 2026-09-15 : voir ADR-015 — le
    référentiel ne reflète que le droit positif vérifié, jamais une mesure non promulguée."""

    code: str
    expression: str
    libelle: str
    abattement_code: str


@dataclass(frozen=True, slots=True)
class RegleArrondi:
    portee: str  # ex. "droits_succession"
    unite: Decimal  # ex. Decimal("0.01") pour un arrondi au centime
    mode: ModeArrondi
    article_code: str | None  # None si la règle relève d'une pratique administrative constante,
    # pas d'un article dédié identifié pendant la vérification P1 (voir referentiel/arrondis.yaml)
    bitemporel: Bitemporel
