"""Schémas de `POST /v1/conversation` et `POST /v1/conversation/{session_id}/repondre` — la
frontière conversationnelle de la phase P6 (LangGraph, `agents/graph.py`).

Distinct de `entree.SimulationRequest` sur un seul point : `option_conjoint` y est optionnel et
vaut `None` par défaut, pas `"sans_objet"` — une absence *volontaire*, qui signale à l'élicitor
qu'il peut poser la question s'il la juge nécessaire (art. 757, décision D7), plutôt qu'une réponse
déjà connue. Les routes sans état (`api.routers.simulation`) n'ont pas cette distinction à faire :
sans élicitor, "sans_objet" est le seul repli sûr.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from devolu.api.schemas.entree import (
    ArbreFamilial,
    Bien,
    Contrat,
    Donation,
    Legs,
    Ref,
    verifier_naissances,
)
from devolu.api.schemas.sortie import FiscaliteOut

OptionConjoint = Literal["quart_pp", "usufruit_total", "non_exercee", "sans_objet"]


class ConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    defunt: Ref
    as_of: date
    famille: ArbreFamilial
    biens: list[Bien] = Field(default_factory=list)
    donations: list[Donation] = Field(default_factory=list)
    legs: list[Legs] = Field(default_factory=list)
    contrats: list[Contrat] = Field(default_factory=list)
    option_conjoint: OptionConjoint | None = None

    @model_validator(mode="after")
    def _naissances_avant_le_deces(self) -> ConversationRequest:
        verifier_naissances(self.famille, self.as_of)
        return self


class ReponseUtilisateur(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reponse: str


class QuestionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    texte: str
    fondement_article: str
    origine: Literal["elicitor", "adversary"]


class EvenementSession(BaseModel):
    """Premier événement SSE (`event: session`) de `POST /v1/conversation` — jamais renvoyé par
    `.../repondre`, qui reprend une session déjà ouverte plutôt que d'en créer une nouvelle."""

    model_config = ConfigDict(extra="forbid")

    session_id: str


class EvenementErreur(BaseModel):
    """Événement SSE (`event: erreur`) — toujours le dernier événement du flux quand il apparaît :
    `ConfigurationNonGeree`, une autre erreur de domaine, ou le filet de sécurité générique (voir
    `api.routers.conversation._flux`, qui documente pourquoi une exception levée ici ne peut plus
    jamais devenir un `ProblemDetail` HTTP une fois le flux commencé)."""

    model_config = ConfigDict(extra="forbid")

    type: str
    title: str
    detail: str


class ResultatConversation(BaseModel):
    """Le même contenu que `sortie.SimulationResponse`, sans dévolution/liquidation détaillées
    (jamais persistées dans `SimulationState`, voir `agents/state.py`) : la conversation expose la
    fiscalité complète et le rapport rédigé, qui sont ce que l'utilisateur d'une conversation
    attend — les écrans qui ont besoin du détail civil utilisent les routes sans état."""

    model_config = ConfigDict(extra="forbid")

    fiscalite: FiscaliteOut
    rapport: str
    avertissements: tuple[str, ...]
    droits_total: Decimal
    # `False` quand la succession elle-même n'a pas pu être liquidée (fait manquant, situation non
    # couverte) : `droits_total` ne couvre alors que les legs et l'assurance-vie — le front doit le
    # présenter comme partiel, jamais comme le total de la succession.
    liquidation_complete: bool
