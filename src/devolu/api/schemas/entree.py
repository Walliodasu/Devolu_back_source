"""Schéma d'entrée de l'API — `SimulationRequest` et ses sous-modèles.

Volontairement sans champ `alias`/`prenom` (décision D5, ADR-005) : seule une référence opaque
(`ref`) identifie chaque personne, et `extra="forbid"` sur chaque modèle refuse tout champ
inconnu — c'est ce qui rend triviale la promesse « aucune donnée nominative dans les prompts »
(CDC §1.6), vérifiée par `tests/security/test_aucune_donnee_nominative.py`.

Structurellement proche de `eval.schema.EntreeCas` (le jeu de référence, phase P1), qui a anticipé
cette forme sans en dépendre (voir sa docstring) : les deux modules restent indépendants par
construction (`eval/` ne doit rien à `api/`, ni l'inverse), même si leurs formes se ressemblent
parce qu'elles décrivent le même domaine.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from devolu.domain.values import REF_PATTERN

RegimeMatrimonial = Literal["communaute_reduite_acquets", "separation_de_biens"]
RoleDemembrement = Literal["usufruitier", "nu_proprietaire", "pleine_propriete"]
ProprieteOuCommun = Literal["propre", "commun"]
OptionConjoint = Literal["quart_pp", "usufruit_total", "non_exercee", "sans_objet"]

# `devolu.domain.values.Ref` est un simple `str` (le domaine ne connaît pas Pydantic, ports avant
# adaptateurs) : cette frontière HTTP est le bon — et le seul — endroit pour faire respecter sa
# convention d'opacité (voir `domain.values.REF_PATTERN`). Trouvé en vérification indépendante de
# P6 : sans cette contrainte, rien n'empêchait un `ref` nominatif ("Marie-Dupont") d'entrer par
# l'API — `LigneCalcul.libelle` l'aurait embarqué tel quel jusqu'au prompt non gardé
# d'`agents/nodes/redactor.py` (décision D5/ADR-005 violée dès le premier cas réel qui choisirait
# des identifiants lisibles plutôt que des codes opaques).
Ref = Annotated[str, StringConstraints(pattern=REF_PATTERN, min_length=1, max_length=64)]

# Un montant saisi : positif ou nul, fini. Sans cette borne, une valeur de bien négative passait
# le schéma et donnait silencieusement 0 € de droits (trouvé en vérification indépendante du front).
Montant = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
# Un âge en années révolues — borne large, mais jamais négatif ni absurde.
Age = Annotated[int, Field(ge=0, le=130)]


class Personne(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    vivant: bool
    date_naissance: date | None = None
    handicap: bool = False


class LienEnfant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enfant: Ref
    parent: Ref


class LienConjoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    epoux_a: Ref
    epoux_b: Ref
    regime: RegimeMatrimonial


class LienPacs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    partenaire_a: Ref
    partenaire_b: Ref


class ArbreFamilial(BaseModel):
    model_config = ConfigDict(extra="forbid")

    personnes: list[Personne]
    liens_enfant: list[LienEnfant] = Field(default_factory=list)
    liens_conjoint: list[LienConjoint] = Field(default_factory=list)
    liens_pacs: list[LienPacs] = Field(default_factory=list)


class Demembrement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_defunt: RoleDemembrement
    tiers_ref: Ref | None = None
    age_usufruitier: Age | None = None


class Bien(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    proprietaire: Ref
    valeur_pleine_propriete: Montant
    propre_ou_commun: ProprieteOuCommun = "propre"
    demembrement: Demembrement | None = None


class Donation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    consentie_par: Ref
    consentie_a: Ref
    date: date
    montant: Montant


class Legs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consenti_par: Ref
    consenti_a: Ref
    montant: Montant


class Prime(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    montant: Montant
    date_versement: date
    age_souscripteur_au_versement: Age


class Contrat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    souscripteur: Ref
    primes: list[Prime] = Field(default_factory=list)
    beneficiaires: list[Ref] = Field(default_factory=list)


class SimulationRequest(BaseModel):
    """Le corps de chaque route de calcul (CDC §2.7) : le cas complet, sans état côté serveur —
    aucun identifiant de session, aucune donnée persistée entre deux requêtes (décision D1)."""

    model_config = ConfigDict(extra="forbid")

    defunt: Ref
    as_of: date
    famille: ArbreFamilial
    biens: list[Bien] = Field(default_factory=list)
    donations: list[Donation] = Field(default_factory=list)
    legs: list[Legs] = Field(default_factory=list)
    contrats: list[Contrat] = Field(default_factory=list)
    option_conjoint: OptionConjoint = "sans_objet"

    @model_validator(mode="after")
    def _naissances_avant_le_deces(self) -> SimulationRequest:
        verifier_naissances(self.famille, self.as_of)
        return self


def verifier_naissances(famille: ArbreFamilial, as_of: date) -> None:
    """Une personne née après le décès rendrait l'âge négatif (barème de l'art. 669) : la requête
    est refusée en 422, jamais calculée — c'était un 500 sur l'usufruit du conjoint. Partagé avec
    `schemas.conversation.ConversationRequest`."""
    for personne in famille.personnes:
        if personne.date_naissance is not None and personne.date_naissance > as_of:
            raise ValueError(
                f"la date de naissance de {personne.ref!r} est postérieure à la date du décès"
            )
