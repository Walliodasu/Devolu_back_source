"""Schéma d'un cas du jeu de référence.

Volontairement autonome : ni `SimulationRequest` (phase P5) ni les modèles de `domain/` (phases
P2-P3) n'existent encore quand ce module est écrit (P1). C'est cohérent avec l'ordre de
dépendance du plan (`.claude/TODO.md`, §4) : le jeu de référence peut — et doit — avancer avant le
moteur, puisqu'il en est la mesure. `EntreeCas` ci-dessous décrit un cas suffisamment précisément
pour qu'un humain (ou, plus tard, le moteur) puisse reconstruire le résultat sans ambiguïté ; nul
besoin qu'il soit déjà la forme finale de l'API — l'ajustement, s'il y en a un, se fera en P4
quand R1-R3 devront réellement consommer ces fixtures.

Aucun cas n'entre dans `eval/cases/` sans sa feuille de calcul associée (`<id>.md`) — voir
CLAUDE.md, « Où trouver quoi ». Un cas dont la vérification n'est pas certaine porte
`statut="a_verifier"` et une `note` expliquant l'incertitude ; le harnais (`eval/harness.py`,
phase P4) doit l'exclure du score tant qu'il n'a pas été confirmé.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Ref = str


class Personne(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    vivant: bool
    # Âge de cette personne à la date `as_of` du cas — suffisant pour les barèmes qui dépendent
    # d'un âge (art. 669, art. 990 I / 757 B) sans avoir à gérer des dates de naissance complètes
    # dans un jeu de référence pensé pour être court et vérifiable à la main.
    age_a_la_reference: int | None = None
    handicap: bool = False


class LienEnfant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enfant: Ref
    parent: Ref


RegimeMatrimonial = Literal["communaute_reduite_acquets", "separation_de_biens"]


class LienConjoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    epoux_a: Ref
    epoux_b: Ref
    regime: RegimeMatrimonial


class ArbreFamilial(BaseModel):
    model_config = ConfigDict(extra="forbid")

    personnes: list[Personne]
    liens_enfant: list[LienEnfant] = Field(default_factory=list)
    liens_conjoint: list[LienConjoint] = Field(default_factory=list)


RoleDemembrement = Literal["usufruitier", "nu_proprietaire", "pleine_propriete"]


class Demembrement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_defunt: RoleDemembrement
    # L'autre partie du démembrement, si ce n'est pas le défunt lui-même (voir ADR pour le cas 10 :
    # le tiers usufruitier n'est pas nécessairement un héritier de cette succession).
    tiers_ref: Ref | None = None
    age_usufruitier_a_la_reference: int | None = None


class Bien(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    proprietaire: Ref
    valeur_pleine_propriete: Decimal
    propre_ou_commun: Literal["propre", "commun"] = "propre"
    demembrement: Demembrement | None = None


class Legs(BaseModel):
    """Legs testamentaire à une personne hors dévolution ab intestat (ex. cas 12, bel-enfant)."""

    model_config = ConfigDict(extra="forbid")

    consenti_par: Ref
    consenti_a: Ref
    montant: Decimal


class Donation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    consentie_par: Ref
    consentie_a: Ref
    date: date
    montant: Decimal


class Prime(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    montant: Decimal
    date_versement: date
    age_souscripteur_au_versement: int


class Contrat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    souscripteur: Ref
    primes: list[Prime]
    # Répartition égale entre bénéficiaires pour le POC — aucun des 9 cas n'exige de quote-part
    # explicite par bénéficiaire ; à étendre si un cas futur en a besoin.
    beneficiaires: list[Ref]


OptionConjoint = Literal["quart_pp", "usufruit_total", "non_exercee", "sans_objet"]


class EntreeCas(BaseModel):
    model_config = ConfigDict(extra="forbid")

    defunt: Ref
    as_of: date  # date du décès ; sert aussi de référence pour tous les âges du cas
    famille: ArbreFamilial
    biens: list[Bien] = Field(default_factory=list)
    donations: list[Donation] = Field(default_factory=list)
    legs: list[Legs] = Field(default_factory=list)
    contrats: list[Contrat] = Field(default_factory=list)
    option_conjoint: OptionConjoint = "sans_objet"


class LigneCalculAttendue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    libelle: str
    montant: Decimal
    article: str


class DroitsHeritierAttendus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heritier_ref: Ref
    lien_parente: str
    part_brute: Decimal
    abattement_residuel: Decimal
    part_taxable: Decimal
    droits_dus: Decimal
    lignes: list[LigneCalculAttendue] = Field(default_factory=list)


class ResultatAttendu(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Fraction exacte en texte ("1/3", "2/5"...), jamais une valeur décimale : un cas de référence
    # ne doit pas coder une quote-part civile en flottant ou en Decimal arrondi (voir ADR-004).
    quotes_parts: dict[Ref, str]
    masse_civile: Decimal
    assiette_fiscale: Decimal
    droits_par_heritier: list[DroitsHeritierAttendus]
    total_droits: Decimal


FamilleCas = Literal[
    "socle",
    "regime",
    "representation",
    "rappel",
    "assurance_vie",
    "demembrement",
    "recomposee",
    "collateral",
    "handicap",
]

MethodeVerification = Literal["simulateur", "bofip", "calcul_manuel", "legifrance"]
StatutVerification = Literal["verifie", "a_verifier"]


class CasEval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    libelle: str
    famille: FamilleCas
    entree: EntreeCas
    attendu: ResultatAttendu
    sources: list[str] = Field(min_length=1)
    methode_verification: MethodeVerification
    statut: StatutVerification = "verifie"
    # Obligatoire si `statut == "a_verifier"` : explique précisément ce qui reste à confirmer et
    # comment (voir le validator ci-dessous, et ADR-015 pour l'exemple qui a motivé ce champ).
    note: str | None = None

    @model_validator(mode="after")
    def _note_obligatoire_si_a_verifier(self) -> CasEval:
        if self.statut == "a_verifier" and not self.note:
            raise ValueError(
                "un cas `a_verifier` doit porter une `note` expliquant l'incertitude "
                "et la manière de la lever"
            )
        return self
