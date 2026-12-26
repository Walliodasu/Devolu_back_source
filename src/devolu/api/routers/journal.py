"""Journal des erreurs du site.

Le site s'exécute dans le navigateur du visiteur : sans cette route, une panne n'y laisserait de
trace que dans sa console. Le rapport rejoint le journal du backend et n'est stocké nulle part
ailleurs. Son schéma (`api.schemas.journal`) empêche d'y glisser une valeur du cas.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, status

from devolu.api.schemas.journal import ErreurSite

router = APIRouter(prefix="/v1/journal", tags=["journal"])

logger = structlog.get_logger(__name__)


@router.post("/erreur-site", status_code=status.HTTP_204_NO_CONTENT)
async def signaler_erreur_site(erreur: ErreurSite) -> None:
    logger.error(
        "erreur_site",
        page=erreur.page,
        type_exception=erreur.type_erreur,
        version_site=erreur.version,
        fichier_js=erreur.fichier,
        ligne_js=erreur.ligne,
        colonne_js=erreur.colonne,
    )
