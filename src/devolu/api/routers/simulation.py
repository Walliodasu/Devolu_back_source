"""Routes de calcul — `POST /v1/devolution`, `/v1/liquidation`, `/v1/droits`, `/v1/simulation`
(CDC §2.7). Toutes sans état (décision D1) : le corps de la requête contient le cas complet,
aucun identifiant de session n'est accepté ni produit.

`/v1/scenarios` (R4, exploration de variantes) n'existe pas ici — hors périmètre du POC (voir
`.claude/TODO.md`, la liste « Reporté après le POC »).
"""

from __future__ import annotations

import time

import structlog
from fastapi import APIRouter, Depends

from devolu.api.converters import construire_family_graph
from devolu.api.deps import get_referentiel
from devolu.api.schemas.entree import SimulationRequest
from devolu.api.schemas.sortie import (
    DevolutionOut,
    DevolutionResponse,
    DroitsResponse,
    FiscaliteOut,
    LiquidationOut,
    LiquidationResponse,
    SimulationResponse,
)
from devolu.domain.errors import ConfigurationNonGeree, FaitManquant
from devolu.domain.resolvers.r1_devolution import Devolution, resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import Liquidation, liquider
from devolu.domain.resolvers.r3_fiscalite import calculer_droits
from devolu.ports.referentiel import ReferentielReader

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1", tags=["calcul"])


def _resoudre_devolution_et_liquidation(
    requete: SimulationRequest, ref: ReferentielReader
) -> tuple[Devolution, Liquidation]:
    """Partagé par `/v1/devolution` et `/v1/liquidation`, qui ont toutes deux besoin des deux —
    R2 ne recalcule jamais une dévolution, il ne fait que la liquider (voir `r2_liquidation`)."""
    graphe = construire_family_graph(requete)
    devolution = resoudre_devolution(
        graphe, requete.defunt, requete.as_of, requete.option_conjoint, ref
    )
    liquidation = liquider(graphe, requete.defunt, devolution.variantes[0], requete.as_of, ref)
    return devolution, liquidation


@router.post("/devolution", response_model=DevolutionResponse)
def poster_devolution(
    requete: SimulationRequest, ref: ReferentielReader = Depends(get_referentiel)
) -> DevolutionResponse:
    """Résout uniquement la dévolution civile — lève `ConfigurationNonGeree` (422, voir
    `api.errors`) si `defunt` n'a aucun descendant vivant ou représenté (ordre 1 seul géré)."""
    graphe = construire_family_graph(requete)
    devolution = resoudre_devolution(
        graphe, requete.defunt, requete.as_of, requete.option_conjoint, ref
    )
    return DevolutionResponse(
        millesime_referentiel=ref.millesime(), devolution=DevolutionOut.depuis(devolution)
    )


@router.post("/liquidation", response_model=LiquidationResponse)
def poster_liquidation(
    requete: SimulationRequest, ref: ReferentielReader = Depends(get_referentiel)
) -> LiquidationResponse:
    """Dévolution puis liquidation (régime matrimonial, démembrement, masse civile art. 922) —
    même limite que `/v1/devolution` sur `ConfigurationNonGeree`."""
    _devolution, liquidation = _resoudre_devolution_et_liquidation(requete, ref)
    return LiquidationResponse(
        millesime_referentiel=ref.millesime(), liquidation=LiquidationOut.depuis(liquidation)
    )


@router.post("/droits", response_model=DroitsResponse)
def poster_droits(
    requete: SimulationRequest, ref: ReferentielReader = Depends(get_referentiel)
) -> DroitsResponse:
    """La fiscalité seule (abattements, rappel des quinze ans, barème, assurance-vie) —
    contrairement à `/v1/devolution` et `/v1/liquidation`, ne lève **pas** `ConfigurationNonGeree`
    ni `FaitManquant` quand `defunt` n'a aucun descendant ou qu'une donnée civile manque : les legs
    et l'assurance-vie ne dépendent jamais d'une dévolution civile pour exister (décision D6),
    comme `/v1/simulation` (voir sa docstring)."""
    graphe = construire_family_graph(requete)
    devolution: Devolution | None = None
    liquidation: Liquidation | None = None
    try:
        devolution = resoudre_devolution(
            graphe, requete.defunt, requete.as_of, requete.option_conjoint, ref
        )
        liquidation = liquider(graphe, requete.defunt, devolution.variantes[0], requete.as_of, ref)
    except (ConfigurationNonGeree, FaitManquant):
        pass
    variante = devolution.variantes[0] if devolution is not None else None
    fiscalite = calculer_droits(graphe, requete.defunt, requete.as_of, ref, variante, liquidation)
    return DroitsResponse(
        millesime_referentiel=ref.millesime(), fiscalite=FiscaliteOut.depuis(fiscalite)
    )


@router.post("/simulation", response_model=SimulationResponse)
def poster_simulation(
    requete: SimulationRequest, ref: ReferentielReader = Depends(get_referentiel)
) -> SimulationResponse:
    """Résultat complet et sourcé en une seule requête (critère de sortie L6, CDC semaine 7,
    < 1,5 s p95 — voir `tests/integration/test_simulation_endpoint.py`).

    Si `defunt` n'a aucun descendant vivant ou représenté (ordre 1 seul géré, périmètre POC) ou
    qu'une donnée civile manque (ex. âge de l'usufruitier), `devolution`/`liquidation` valent
    `null` plutôt que de faire échouer toute la réponse : la fiscalité reste calculable par
    ailleurs (legs, assurance-vie), et le signal de cette dégradation est explicite dans
    `avertissement` — jamais silencieux (NFR « aveu d'ignorance »).
    """
    debut = time.perf_counter()
    graphe = construire_family_graph(requete)

    devolution: Devolution | None = None
    liquidation: Liquidation | None = None
    avertissement: str | None = None
    try:
        devolution = resoudre_devolution(
            graphe, requete.defunt, requete.as_of, requete.option_conjoint, ref
        )
        liquidation = liquider(graphe, requete.defunt, devolution.variantes[0], requete.as_of, ref)
    except (ConfigurationNonGeree, FaitManquant) as exc:
        avertissement = str(exc)

    variante = devolution.variantes[0] if devolution is not None else None
    fiscalite = calculer_droits(graphe, requete.defunt, requete.as_of, ref, variante, liquidation)

    duree_ms = (time.perf_counter() - debut) * 1000
    logger.info("simulation_calculee", duree_ms=round(duree_ms, 1))

    return SimulationResponse(
        millesime_referentiel=ref.millesime(),
        devolution=DevolutionOut.depuis(devolution) if devolution is not None else None,
        liquidation=LiquidationOut.depuis(liquidation) if liquidation is not None else None,
        fiscalite=FiscaliteOut.depuis(fiscalite),
        avertissement=avertissement,
    )
