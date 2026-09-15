"""Routes publiques du référentiel (UC-08) — indexables, sans inscription, `Cache-Control` long
puisque le référentiel ne change qu'au chargement du processus (décision D2).

Le port `ReferentielReader` n'expose que des lectures par clé (`abattement(lien_parente, as_of)`,
`bareme(lien_parente, as_of)`, `citations(codes)`...), jamais de méthode « lister tout » — ce
n'était pas nécessaire avant que ces routes existent. `_LIENS_PARENTE_CONNUS` énumère donc les
codes que le POC sait interroger (`referentiel/liens_parente.yaml`) plutôt que d'ajouter au port
une capacité de balayage que rien d'autre ne demande encore ; un lien manquant à cette liste est
silencieusement absent de `/abattements` et `/baremes`, pas une erreur — voir
`.claude/TODO.md`, L6, pour son extension si l'explorateur public (UC-08) sort du périmètre reporté.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse

from devolu.api.deps import get_referentiel
from devolu.api.errors import probleme
from devolu.domain.errors import ReferentielIncomplet
from devolu.domain.referentiel.models import Abattement, Bareme, Citation
from devolu.ports.referentiel import ReferentielReader

router = APIRouter(prefix="/v1/referentiel", tags=["referentiel"])

_CACHE_CONTROL = "public, max-age=86400"

_LIENS_PARENTE_CONNUS = (
    "enfant",
    "conjoint",
    "partenaire_pacs",
    "frere_soeur",
    "neveu_niece",
    "parent_eloigne",
    "autre",
    "handicap",
    "assurance_vie_990i",
    "assurance_vie_757b",
)


def _abattement_public(a: Abattement) -> dict[str, object]:
    return {
        "code": a.code,
        "libelle": a.libelle,
        "lien_parente": a.lien_parente,
        "montant": str(a.montant),
        "portee": a.portee,
        "article_code": a.article_code,
    }


def _bareme_public(b: Bareme) -> dict[str, object]:
    return {
        "code": b.code,
        "lien_parente": b.lien_parente,
        "article_code": b.article_code,
        "tranches": [
            {
                "borne_inf": str(t.borne_inf),
                "borne_sup": str(t.borne_sup) if t.borne_sup is not None else None,
                "taux": str(t.taux),
            }
            for t in sorted(b.tranches, key=lambda t: t.rang)
        ],
    }


def _citation_publique(c: Citation) -> dict[str, str]:
    return {"article_code": c.article_code, "extrait": c.extrait, "url": c.url, "ancre": c.ancre}


@router.get("/regles")
def lister_regles(
    response: Response, ref: ReferentielReader = Depends(get_referentiel)
) -> dict[str, object]:
    """Index minimal : millésime en vigueur et les liens de parenté interrogeables par les deux
    routes ci-dessous — un point d'entrée stable pour un client qui découvre l'API."""
    response.headers["Cache-Control"] = _CACHE_CONTROL
    return {
        "millesime_referentiel": ref.millesime(),
        "liens_parente_disponibles": list(_LIENS_PARENTE_CONNUS),
    }


@router.get("/abattements")
def lister_abattements(
    response: Response,
    as_of: date,
    ref: ReferentielReader = Depends(get_referentiel),
) -> dict[str, object]:
    response.headers["Cache-Control"] = _CACHE_CONTROL
    abattements = []
    for lien in _LIENS_PARENTE_CONNUS:
        a = ref.abattement(lien, as_of)
        if a is not None:
            abattements.append(_abattement_public(a))
    return {"as_of": as_of.isoformat(), "abattements": abattements}


@router.get("/baremes/{code}", response_model=None)
def lire_bareme(
    code: str,
    response: Response,
    as_of: date,
    ref: ReferentielReader = Depends(get_referentiel),
) -> dict[str, object] | JSONResponse:
    """`code` est un lien de parenté (ex. `"enfant"`), pas un code de barème interne — cohérent
    avec `ReferentielReader.bareme(lien_parente, as_of)`, la seule méthode du port qui les
    retourne.

    `as_of` en dehors de la plage couverte par le référentiel (`ReferentielIncomplet`) est un 404
    ici, jamais un 500 : sur une route publique en lecture, une date hors plage est une entrée
    client tout à fait prévisible, pas une panne interne — trouvé par la vérification indépendante
    de la phase P5."""
    if code not in _LIENS_PARENTE_CONNUS:
        return probleme(
            status_code=404,
            title="Lien de parenté inconnu",
            detail=f"{code!r} n'est pas un lien de parenté interrogeable par cette route.",
        )
    try:
        bareme = ref.bareme(code, as_of)
    except ReferentielIncomplet:
        return probleme(
            status_code=404,
            title="Aucun barème à cette date",
            detail=f"Aucun barème pour {code!r} visible au {as_of.isoformat()}.",
        )
    response.headers["Cache-Control"] = _CACHE_CONTROL
    return {"as_of": as_of.isoformat(), "bareme": _bareme_public(bareme)}


@router.get("/articles/{code}", response_model=None)
def lire_article(
    code: str, response: Response, ref: ReferentielReader = Depends(get_referentiel)
) -> dict[str, object] | JSONResponse:
    """`code` est le code interne d'un article (ex. `"CGI-779"`), pas son numéro d'article seul —
    voir `referentiel/articles.yaml`."""
    citations = ref.citations([code])
    if not citations:
        return probleme(
            status_code=404,
            title="Article introuvable",
            detail=f"Aucune citation enregistrée pour le code {code!r}.",
        )
    response.headers["Cache-Control"] = _CACHE_CONTROL
    return {"article": _citation_publique(citations[0])}
