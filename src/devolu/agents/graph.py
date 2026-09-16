"""Le graphe LangGraph — la machine à états de la phase P6 réduite (voir `.claude/TODO.md`,
§0 ter : élicitation, agent adverse, citateur — le CDC §2.6 décrit un lot plus large, avec un
optimiseur, hors périmètre du POC).

Ordre des nœuds : `elicitor → devolution → liquidation → fiscal → adversary → redactor →
citator`, avec deux boucles bornées à deux passages chacune pour garantir la terminaison
(`adversary → elicitor` quand un fait bloquant ou un constat de silence reste à poser ;
`citator → redactor` quand une phrase du brouillon a dû être supprimée faute de source).

Les résolveurs (`_devolution`, `_liquidation`, `_fiscal`) sont de fines enveloppes autour de
`domain.resolvers.*`, aucun LLM : elles dégradent gracieusement sur `ConfigurationNonGeree` /
`FaitManquant` exactement comme `api.routers.simulation.poster_simulation` (décision D6, phase
P5) — jamais une exception qui remonte brute au client de la conversation.
"""

from __future__ import annotations

from functools import partial
from typing import Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from devolu.agents.nodes.adversary import a_encore_des_constats_bloquants, adversary, detecter
from devolu.agents.nodes.citator import citator
from devolu.agents.nodes.elicitor import MAX_ITERATIONS as ELICITOR_MAX_ITERATIONS
from devolu.agents.nodes.elicitor import elicitor
from devolu.agents.nodes.redactor import redactor
from devolu.agents.state import (
    SimulationState,
    as_of_de,
    family_graph_de,
    fiscalite_vers_json,
    liquidation_de,
    liquidation_vers_json,
)
from devolu.domain.case.models import FamilyGraph
from devolu.domain.errors import ConfigurationNonGeree, FaitManquant
from devolu.domain.resolvers.r1_devolution import Devolution, resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import calculer_droits
from devolu.ports.llm import LLMRouter
from devolu.ports.referentiel import ReferentielReader


def _resoudre_devolution_sure(
    state: SimulationState, case: FamilyGraph, ref: ReferentielReader
) -> tuple[Devolution | None, str | None]:
    """Rejoue R1 — jamais persisté dans l'état (voir `agents/state.py` sur `Fraction`) : chaque
    nœud qui en a besoin l'appelle lui-même, à quelques microsecondes près.

    `option_conjoint` vaut toujours une valeur concrète à ce stade : `elicitor` (le premier nœud
    du graphe, voir `construire_graphe`) le fixe systématiquement avant de laisser passer la
    main — `"non_exercee"` par défaut s'il n'a rien pu élire (voir sa docstring). Le repli
    ci-dessous n'est donc là que pour le type checker, jamais atteint en pratique."""
    option_conjoint = state.get("option_conjoint") or "non_exercee"
    try:
        return (
            resoudre_devolution(case, state["defunt"], as_of_de(state), option_conjoint, ref),
            None,
        )
    except ConfigurationNonGeree as exc:
        return None, str(exc)


def _ajouter_avertissement(state: SimulationState, avertissement: str) -> tuple[str, ...]:
    """Ajoute `avertissement` sans le dupliquer — les nœuds de résolveur (`_devolution`,
    `_liquidation`) tournent plusieurs fois par conversation (boucle `adversary → elicitor`) et
    lèvent le même `ConfigurationNonGeree`/`FaitManquant` identique tant que le fait qui en est la
    cause n'est pas résolu : sans cette déduplication, le rapport final répéterait le même
    avertissement une fois par passage dans la boucle."""
    existants = state.get("avertissements", ())
    if avertissement in existants:
        return existants
    return (*existants, avertissement)


def _devolution(state: SimulationState, ref: ReferentielReader) -> SimulationState:
    case = family_graph_de(state)
    _, avertissement = _resoudre_devolution_sure(state, case, ref)
    if avertissement is None:
        return {**state}
    return {**state, "avertissements": _ajouter_avertissement(state, avertissement)}


def _liquidation(state: SimulationState, ref: ReferentielReader) -> SimulationState:
    case = family_graph_de(state)
    devolution, _ = _resoudre_devolution_sure(state, case, ref)
    if devolution is None:
        return {**state, "liquidation": None}
    try:
        liquidation = liquider(case, state["defunt"], devolution.variantes[0], as_of_de(state), ref)
    except FaitManquant as exc:
        return {
            **state,
            "liquidation": None,
            "avertissements": _ajouter_avertissement(state, str(exc)),
        }
    return {**state, "liquidation": liquidation_vers_json(liquidation)}


def _fiscal(state: SimulationState, ref: ReferentielReader) -> SimulationState:
    case = family_graph_de(state)
    devolution, _ = _resoudre_devolution_sure(state, case, ref)
    variante = devolution.variantes[0] if devolution is not None else None
    fiscalite = calculer_droits(
        case, state["defunt"], as_of_de(state), ref, variante, liquidation_de(state)
    )
    return {**state, "fiscalite": fiscalite_vers_json(fiscalite)}


def _route_apres_adversary(state: SimulationState) -> Literal["elicitor", "redactor"]:
    if (
        a_encore_des_constats_bloquants(state)
        and state.get("iterations_elicitor", 0) < ELICITOR_MAX_ITERATIONS
    ):
        return "elicitor"
    silence_restant = any(
        not constat.bloquant and constat.code not in state.get("alertes_posees", ())
        for constat in detecter(family_graph_de(state), state["defunt"])
    )
    if silence_restant:
        # Reboucle par l'élicitor (qui n'aura rien à faire) pour rejouer le pipeline jusqu'au
        # prochain passage par l'agent adverse, seul point qui pose les constats de silence.
        #
        # Volontairement SANS condition sur `iterations_adversary` ici (correctif, vérification
        # indépendante P6) : `adversary` lui-même sait toujours faire progresser `alertes_posees`
        # qu'il lui reste ou non du budget de questions interactives (voir
        # `agents/nodes/adversary.py::_acter_sans_question`, qui acte tous les constats restants
        # d'un coup, sans LLM ni `interrupt()`, une fois `MAX_ITERATIONS` atteint) — chaque passage
        # ici réduit donc strictement l'ensemble des codes non encore dans `alertes_posees`,
        # jusqu'à ce que `silence_restant` devienne faux. Reposer cette condition sur
        # `ELICITOR_MAX_ITERATIONS` (comme avant ce correctif) empêchait `adversary` d'être
        # rappelé une dernière fois une fois son propre budget épuisé : les constats de silence
        # au-delà de `MAX_ITERATIONS` simultanés n'étaient alors ni posés, ni actés en
        # avertissement — silencieusement perdus, à l'encontre de CLAUDE.md (« une configuration
        # non couverte est signalée, jamais approximée »).
        return "elicitor"
    return "redactor"


def _route_apres_citator(state: SimulationState) -> str:
    return END if state.get("termine", False) else "redactor"


def construire_graphe(
    ref: ReferentielReader, llm: LLMRouter, checkpointer: BaseCheckpointSaver[str]
) -> CompiledStateGraph[SimulationState, None, SimulationState, SimulationState]:
    """Construit et compile le graphe. `checkpointer` est obligatoire : sans lui, `interrupt()`
    (`nodes/elicitor.py`, `nodes/adversary.py`) ne peut pas suspendre puis reprendre l'exécution
    à la bonne étape — voir `adapters/redis/checkpoints.py` pour l'implémentation réelle."""
    graphe = StateGraph(SimulationState)

    graphe.add_node("elicitor", partial(elicitor, ref=ref, llm=llm))
    graphe.add_node("devolution", partial(_devolution, ref=ref))
    graphe.add_node("liquidation", partial(_liquidation, ref=ref))
    graphe.add_node("fiscal", partial(_fiscal, ref=ref))
    graphe.add_node("adversary", partial(adversary, llm=llm))
    graphe.add_node("redactor", partial(redactor, llm=llm))
    graphe.add_node("citator", citator)

    graphe.add_edge(START, "elicitor")
    graphe.add_edge("elicitor", "devolution")
    graphe.add_edge("devolution", "liquidation")
    graphe.add_edge("liquidation", "fiscal")
    graphe.add_edge("fiscal", "adversary")
    graphe.add_conditional_edges(
        "adversary", _route_apres_adversary, {"elicitor": "elicitor", "redactor": "redactor"}
    )
    graphe.add_edge("redactor", "citator")
    graphe.add_conditional_edges(
        "citator", _route_apres_citator, {"redactor": "redactor", END: END}
    )

    return graphe.compile(checkpointer=checkpointer)
