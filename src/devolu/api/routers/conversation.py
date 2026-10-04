"""`POST /v1/conversation` (SSE) et `POST /v1/conversation/{session_id}/repondre` — l'entrée
conversationnelle de la phase P6 (LangGraph : élicitation, agent adverse, citateur — voir
`agents/graph.py`).

Contrairement aux routes de `api.routers.simulation` (décision D1, sans état), une conversation a
un état — le temps qu'un `interrupt()` attende une réponse (TTL 2 h, décision D5/D8, voir
`adapters.redis.checkpoints`). `session_id` est un `uuid4` anonyme, jamais dérivé d'une donnée du
cas : rien dans la clé Redis ni dans l'état persisté ne permet de remonter à une identité.

SSE plutôt qu'une réponse JSON unique : le pipeline peut enchaîner plusieurs questions (l'agent
adverse puis l'élicitor, ou l'inverse — voir la boucle `adversary → elicitor`) avant d'aboutir ;
chaque pause devient un événement `question`, le dernier événement est toujours `resultat`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from typing import Any, cast

import structlog
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, StreamingResponse
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, RunnableConfig  # type: ignore[attr-defined]

from devolu.agents.state import SimulationState, etat_initial, fiscalite_de, liquidation_de
from devolu.api.deps import get_graphe
from devolu.api.errors import probleme
from devolu.api.schemas.conversation import (
    ConversationRequest,
    EvenementErreur,
    EvenementSession,
    QuestionOut,
    ReponseUtilisateur,
    ResultatConversation,
)
from devolu.api.schemas.entree import SimulationRequest as CaseInterne
from devolu.api.schemas.sortie import FiscaliteOut
from devolu.domain.errors import ConfigurationNonGeree, DomainError

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/v1/conversation", tags=["conversation"])

_Graphe = CompiledStateGraph[SimulationState, None, SimulationState, SimulationState]


def _reponses_sse(
    modele_union: object, *evenements: tuple[str, str]
) -> dict[int | str, dict[str, Any]]:
    """Documente le contrat SSE dans `openapi.json` — dette payée le 2026-09-16 (voir
    `.claude/TODO.md`, lot F) : sans ce module, `/v1/conversation` déclarait `application/json`
    avec un schéma vide, en violation de la garantie D11/ADR-011 (« toute rupture de contrat est un
    diff d'`openapi.json` en CI »), puisque `StreamingResponse` échappe à l'inférence automatique
    de FastAPI. `modele_union` (passé via `"model"`) force l'enregistrement des schémas cités dans
    `components.schemas` — sans lui, les `$ref` ci-dessous pointeraient dans le vide ; FastAPI
    ajoute alors de lui-même une alternative `application/json` (le mécanisme qui enregistre le
    modèle suppose une réponse JSON) que `main.py::_generer_openapi` retire ensuite, puisqu'elle ne
    correspond à aucune réponse réellement produite par ces routes.

    `evenements` : couples `(nom_evenement_sse, nom_schema)`, ex. `("question", "QuestionOut")` —
    `nom_evenement_sse` est ce qui apparaît après `event:` sur le fil, `nom_schema` la forme de son
    `data:`."""
    return {
        200: {
            "model": modele_union,
            "description": (
                "Flux Server-Sent Events (`text/event-stream`) : chaque événement porte un nom "
                "(`event: "
                + "|".join(nom_evt for nom_evt, _ in evenements)
                + "`) qui détermine la forme de son `data:` — voir "
                + ", ".join(f"`{nom_evt}` → {nom_schema}" for nom_evt, nom_schema in evenements)
                + "."
            ),
            "content": {
                "text/event-stream": {
                    "schema": {
                        "oneOf": [
                            {"$ref": f"#/components/schemas/{nom_schema}"}
                            for _, nom_schema in evenements
                        ]
                    }
                }
            },
        }
    }


def _evenement(nom: str, donnees: dict[str, Any]) -> str:
    return f"event: {nom}\ndata: {json.dumps(donnees, ensure_ascii=False)}\n\n"


def _flux(
    graphe: _Graphe, entree: SimulationState | Command[Any], config: RunnableConfig
) -> Iterator[str]:
    # Contrairement aux routes sans état (`api.routers.simulation`), une exception levée ici ne
    # peut plus jamais devenir un `ProblemDetail` HTTP propre : le statut 200 et les en-têtes SSE
    # sont déjà envoyés dès qu'`itertools` commence à tirer ce générateur (Starlette). La lever
    # laisserait la connexion se rompre sans explication (`RuntimeError: response already
    # started`, constaté en le vérifiant réellement plutôt qu'en le supposant) — elle doit donc
    # devenir un événement `erreur` explicite, jamais remonter telle quelle.
    try:
        brut = graphe.invoke(entree, config)
    except ConfigurationNonGeree as exc:
        logger.error("conversation_configuration_non_geree", type_exception=type(exc).__name__)
        yield _evenement(
            "erreur",
            {
                "type": "https://devolu.app/erreurs/configuration-non-geree",
                "title": "Configuration juridique hors périmètre",
                "detail": str(exc),
            },
        )
        return
    except DomainError as exc:
        logger.error("conversation_erreur_domaine", type_exception=type(exc).__name__)
        yield _evenement(
            "erreur",
            {
                "type": "https://devolu.app/erreurs/erreur-domaine",
                "title": "Erreur de domaine",
                "detail": "Le calcul n'a pas pu aboutir pour une raison interne au référentiel ou "
                "au moteur de calcul.",
            },
        )
        return
    except Exception as exc:
        # Filet de sécurité générique, symétrique du gestionnaire `_fallback` d'`api.errors`
        # (`Exception` -> 500 `ProblemDetail`) : ce dernier ne peut jamais s'appliquer ici (le
        # statut 200 est déjà envoyé, voir le commentaire ci-dessus), donc toute exception qui
        # n'est ni `ConfigurationNonGeree` ni `DomainError` doit être rattrapée explicitement ici
        # plutôt que de casser la connexion sans explication. Trouvé en vérification indépendante
        # (P6) : un `GraphRecursionError` de LangGraph (borne interne à ~10000 super-étapes) n'est
        # ni l'un ni l'autre et échappait donc aux deux `except` ci-dessus tant qu'un cycle du
        # graphe pouvait tourner sans jamais progresser (voir `agents/nodes/adversary.py`, correctif
        # sur `regime_matrimonial`) — jamais son message (peut porter un fragment de valeur
        # applicative), seulement son type, comme `observability.logging`.
        logger.error("conversation_erreur_non_geree", type_exception=type(exc).__name__)
        yield _evenement(
            "erreur",
            {
                "type": "https://devolu.app/erreurs/erreur-interne",
                "title": "Erreur interne",
                "detail": "Une erreur inattendue est survenue pendant le calcul.",
            },
        )
        return

    resultat = cast(SimulationState, brut)
    # `__interrupt__` est une clé que LangGraph injecte lui-même dans la sortie d'`invoke()`,
    # jamais un champ de `SimulationState` (voir `agents/state.py`) — d'où le `cast` séparé ici.
    interruptions = cast("list[Any]", brut.get("__interrupt__"))
    if interruptions:
        question = QuestionOut(**interruptions[0].value)
        yield _evenement("question", question.model_dump(mode="json"))
        return

    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None, "fiscal a toujours tourné avant que termine=True ne soit posé"
    sortie = ResultatConversation(
        fiscalite=FiscaliteOut.depuis(fiscalite),
        rapport=resultat.get("rapport_final") or "",
        avertissements=tuple(resultat.get("avertissements", ())),
        droits_total=fiscalite.total,
        liquidation_complete=liquidation_de(resultat) is not None,
    )
    yield _evenement("resultat", sortie.model_dump(mode="json"))


@router.post(
    "",
    responses=_reponses_sse(
        EvenementSession | QuestionOut | ResultatConversation | EvenementErreur,
        ("session", "EvenementSession"),
        ("question", "QuestionOut"),
        ("resultat", "ResultatConversation"),
        ("erreur", "EvenementErreur"),
    ),
)
def demarrer_conversation(
    requete: ConversationRequest, graphe: _Graphe = Depends(get_graphe)
) -> StreamingResponse:
    """Ouvre une conversation : `session_id` (uuid4 anonyme) est renvoyé dans le premier
    événement SSE, à réutiliser pour `POST /v1/conversation/{session_id}/repondre`."""
    session_id = str(uuid.uuid4())
    case = CaseInterne(
        defunt=requete.defunt,
        as_of=requete.as_of,
        famille=requete.famille,
        biens=requete.biens,
        donations=requete.donations,
        legs=requete.legs,
        contrats=requete.contrats,
    )
    etat = etat_initial(case, requete.defunt, requete.as_of, requete.option_conjoint)
    config: RunnableConfig = {"configurable": {"thread_id": session_id}}
    logger.info("conversation_demarree", session_id=session_id)

    def _flux_avec_session_id() -> Iterator[str]:
        yield _evenement("session", {"session_id": session_id})
        yield from _flux(graphe, etat, config)

    return StreamingResponse(_flux_avec_session_id(), media_type="text/event-stream")


@router.post(
    "/{session_id}/repondre",
    response_model=None,
    responses=_reponses_sse(
        QuestionOut | ResultatConversation | EvenementErreur,
        ("question", "QuestionOut"),
        ("resultat", "ResultatConversation"),
        ("erreur", "EvenementErreur"),
    ),
)
def repondre(
    session_id: str, corps: ReponseUtilisateur, graphe: _Graphe = Depends(get_graphe)
) -> StreamingResponse | JSONResponse:
    """Reprend une conversation suspendue par un `interrupt()`. 404 si `session_id` ne correspond
    à aucun checkpoint encore valide (jamais ouverte, ou expirée — TTL 2 h)."""
    config: RunnableConfig = {"configurable": {"thread_id": session_id}}
    if not graphe.get_state(config).values:
        return probleme(
            status_code=404,
            title="Session de conversation introuvable",
            detail="Cette session n'existe pas ou a expiré (TTL 2 h).",
            type_="https://devolu.app/erreurs/session-introuvable",
        )
    logger.info("conversation_reponse", session_id=session_id)
    return StreamingResponse(
        _flux(graphe, Command(resume=corps.reponse), config), media_type="text/event-stream"
    )
