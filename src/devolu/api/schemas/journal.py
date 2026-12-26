"""Rapport d'erreur envoyé par le site (`POST /v1/journal/erreur-site`).

Chaque champ est une énumération, un motif fermé ou un entier borné : aucun ne peut transporter le
texte d'une erreur, qui citerait parfois une valeur saisie. Le message et la pile restent dans le
navigateur ; `fichier`, `ligne` et `colonne` désignent un endroit du code publié, rien du cas.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class ErreurSite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: Literal["accueil", "cas", "resultat", "conversation", "atelier", "autre"]
    type_erreur: Annotated[
        str, Field(max_length=40, pattern=r"^[A-Za-z]*(Error|Exception|ErrorResponse)$")
    ]
    version: Annotated[str, Field(pattern=r"^(dev|[0-9a-f]{7,40})$")]
    fichier: Annotated[
        str | None,
        Field(pattern=r"^(main|chunk|polyfills|scripts)-[A-Z0-9]{8}\.js$"),
    ] = None
    ligne: Annotated[int | None, Field(ge=1, le=10_000_000)] = None
    colonne: Annotated[int | None, Field(ge=1, le=10_000_000)] = None
