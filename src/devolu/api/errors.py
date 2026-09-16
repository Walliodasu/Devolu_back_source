"""Erreurs API au format RFC 9457 (`application/problem+json`).

Aucune route ne lève de `HTTPException` nue et aucun gestionnaire ne renvoie de corps d'erreur
ad hoc : tout passe par `ProblemDetail`, construit ici ou par les gestionnaires installés par
`install_exception_handlers`. C'est la seule source de réponses d'erreur du backend.

Les erreurs de domaine (`DomainError` et ses sous-classes — voir `devolu.domain.errors`) sont
mappées vers `ProblemDetail` par `_domaine` ci-dessous, ajouté à la phase P5 quand les résolveurs
ont commencé à les lever réellement. `ConfigurationNonGeree` seule a sa propre catégorie
(422, « configuration juridique hors périmètre ») : c'est la matérialisation directe de la NFR
« aveu d'ignorance » (CDC) à la frontière HTTP — le client doit pouvoir la distinguer sans
grep-parser le texte de `detail`. Les autres sous-classes (données internes incomplètes ou
incohérentes plutôt qu'une limite de périmètre assumée) restent un 500 générique."""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

from devolu.domain.errors import ConfigurationNonGeree, DomainError, FaitManquant

PROBLEM_CONTENT_TYPE = "application/problem+json"

logger = structlog.get_logger(__name__)


class ProblemDetail(BaseModel):
    """Corps d'erreur conforme à la RFC 9457.

    `type` est une URI stable identifiant la catégorie d'erreur ; `about:blank` sert de valeur
    par défaut tant qu'aucune catégorie plus précise n'est définie. Les champs additionnels
    (`erreurs`, etc.) sont acceptés : la RFC les nomme « extension members ».
    """

    model_config = ConfigDict(extra="allow")

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None


def probleme(
    *,
    status_code: int,
    title: str,
    detail: str | None = None,
    type_: str = "about:blank",
    **extensions: Any,
) -> JSONResponse:
    """Construit une réponse d'erreur RFC 9457. Point de passage unique pour en émettre une."""
    corps = ProblemDetail(type=type_, title=title, status=status_code, detail=detail, **extensions)
    return JSONResponse(
        status_code=status_code,
        content=corps.model_dump(exclude_none=True),
        media_type=PROBLEM_CONTENT_TYPE,
    )


def install_exception_handlers(app: FastAPI) -> None:
    """Installe les gestionnaires globaux. Appelé une fois, dans `create_app()`."""

    @app.exception_handler(RequestValidationError)
    async def _validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return probleme(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Requête invalide",
            detail="Le corps de la requête ne respecte pas le schéma attendu.",
            type_="https://devolu.app/erreurs/requete-invalide",
            erreurs=exc.errors(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return probleme(status_code=exc.status_code, title=str(exc.detail))

    @app.exception_handler(ConfigurationNonGeree)
    async def _configuration_non_geree(
        _request: Request, exc: ConfigurationNonGeree
    ) -> JSONResponse:
        return probleme(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Configuration juridique hors périmètre",
            detail=str(exc),
            type_="https://devolu.app/erreurs/configuration-non-geree",
        )

    @app.exception_handler(FaitManquant)
    async def _fait_manquant(_request: Request, exc: FaitManquant) -> JSONResponse:
        # Les routes de calcul sans état (`/v1/simulation`…) n'ont pas d'élicitor pour reformuler
        # la question : le client reçoit directement le fait manquant, machine-lisible (`code`,
        # `fondement_article`), plutôt qu'un 500 générique — même famille que
        # `ConfigurationNonGeree` (« aveu d'ignorance »), catégorie distincte parce que la cause
        # diffère (donnée d'entrée absente, pas configuration juridique hors périmètre).
        return probleme(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="Fait manquant pour le calcul",
            detail=str(exc),
            type_="https://devolu.app/erreurs/fait-manquant",
            code=exc.code,
            fondement_article=exc.fondement_article,
            ref=exc.ref,
        )

    @app.exception_handler(DomainError)
    async def _domaine(request: Request, exc: DomainError) -> JSONResponse:
        # Sous-classes autres que ConfigurationNonGeree (voir docstring du module) : une donnée du
        # référentiel manquante ou incohérente, jamais approximée — journalisée par type, jamais
        # par message (celui-ci peut porter un fragment de valeur applicative).
        logger.error(
            "erreur_domaine",
            type_exception=type(exc).__name__,
            chemin=request.url.path,
        )
        return probleme(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            title="Erreur de domaine",
            detail="Le calcul n'a pas pu aboutir pour une raison interne au référentiel ou au "
            "moteur de calcul.",
            type_="https://devolu.app/erreurs/erreur-domaine",
        )

    @app.exception_handler(Exception)
    async def _fallback(request: Request, exc: Exception) -> JSONResponse:
        # On journalise le type de l'exception et le chemin, jamais son message : celui-ci peut
        # contenir un fragment de valeur applicative (cf. observability.logging, filtre de clés).
        logger.error(
            "erreur_non_geree",
            type_exception=type(exc).__name__,
            chemin=request.url.path,
        )
        return probleme(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            title="Erreur interne",
            detail="Une erreur inattendue est survenue.",
        )
