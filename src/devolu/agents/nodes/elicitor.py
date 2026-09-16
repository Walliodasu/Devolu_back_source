"""L'élicitor — décision D8 (ADR-008) : un `MissingFact` n'est jamais une question rédigée a
priori, il est produit par le point exact où un calcul en a besoin. Le LLM ne fait que le mettre
en mots via `agents/nodes/adversary.formuler_relance` (constats bloquants) ou le gabarit dédié
ci-dessous (option du conjoint) ; classer la réponse reçue en valeur légale reste déterministe
(`_classer_age`, `_classer_option_conjoint`) — décider quelle option juridique l'utilisateur a
choisie est une décision, jamais une reformulation (CLAUDE.md, « le LLM ne calcule ni ne décide
jamais »).

Deux faits, et seulement deux, déclenchent une pause réelle (`langgraph.types.interrupt`) :
- **l'âge de l'usufruitier**, relayé par l'agent adverse (`adversary.Constat`, code
  `"age_usufruitier"`) quand un bien est démembré sans lui — sans quoi R2 lève `FaitManquant`
  (voir `domain.resolvers.r2_liquidation`) ;
- **l'option du conjoint survivant** (art. 757, décision D7) — détectée ici directement, en
  rejouant R1 spéculativement : ce n'est jamais une exception, R1 la matérialise en renvoyant
  plusieurs `DevolutionVariante` quand l'option existe et n'est pas fixée en entrée.

Le régime matrimonial (constat `"regime_matrimonial"` de l'agent adverse) n'est volontairement
jamais bouclé ici : y répondre supposerait de faire apparaître un lien conjugal entier (les deux
époux, un régime) à partir d'une réponse en langage libre, pas une seule valeur substituable — il
reste posé une fois par l'agent adverse puis acté comme avertissement (voir
`agents/graph.py`).

Borne de terminaison : `iterations_elicitor` (max `MAX_ITERATIONS`) compte les questions
effectivement posées par ce nœud, tous faits confondus — au-delà, l'élicitor cesse de demander et
laisse le résolveur suivant exposer l'ambiguïté restante exactement comme le fait déjà l'API sans
état (plusieurs `DevolutionVariante`, ou un avertissement) : jamais une valeur devinée.
"""

from __future__ import annotations

import dataclasses
import re

from langgraph.types import interrupt

from devolu.agents.nodes.adversary import detecter, formuler_relance
from devolu.agents.state import (
    EchangeElicitation,
    Question,
    SimulationState,
    as_of_de,
    case_de,
    case_vers_json,
)
from devolu.api.converters import construire_family_graph
from devolu.api.schemas.entree import SimulationRequest
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import OptionConjoint, resoudre_devolution
from devolu.ports.llm import LLMRouter
from devolu.ports.referentiel import ReferentielReader

MAX_ITERATIONS = 2

_ARTICLE_CONJOINT = "C. civ. art. 757"

_GABARIT_OPTION_CONJOINT = (
    "Tu rédiges une question brève et neutre, en français, pour un utilisateur qui simule une "
    "succession. Le conjoint survivant, {conjoint}, peut choisir entre le quart de la succession "
    "en pleine propriété et la totalité en usufruit (art. 757 du Code civil) : demande-lui "
    "laquelle il choisit, sans donner toi-même d'avis ni de conseil."
)

_PATTERN_AGE = re.compile(r"(\d{1,3})")


def _classer_option_conjoint(reponse: str) -> OptionConjoint | None:
    texte = reponse.strip().lower()
    if "usufruit" in texte:
        return "usufruit_total"
    if "quart" in texte or "pleine" in texte or "1/4" in texte:
        return "quart_pp"
    return None


def _classer_age(reponse: str) -> int | None:
    match = _PATTERN_AGE.search(reponse)
    if match is None:
        return None
    age = int(match.group(1))
    return age if 0 <= age <= 120 else None


def _appliquer_age_usufruitier(
    case: SimulationRequest, bien_ref: str, age: int
) -> SimulationRequest:
    """Reconstruit `case` (la représentation pydantic de la frontière HTTP, voir `agents/state.py`
    sur le choix de ce type plutôt que `FamilyGraph`) avec l'âge d'usufruitier renseigné sur le
    bien visé — `model_copy` plutôt qu'une mutation en place, ces modèles n'étant pas gelés."""
    nouveaux_biens = [
        bien.model_copy(
            update={"demembrement": bien.demembrement.model_copy(update={"age_usufruitier": age})}
        )
        if bien.ref == bien_ref and bien.demembrement is not None
        else bien
        for bien in case.biens
    ]
    return case.model_copy(update={"biens": nouveaux_biens})


def elicitor(state: SimulationState, ref: ReferentielReader, llm: LLMRouter) -> SimulationState:
    # `case_de` plutôt qu'un accès direct à `state["case"]` (voir `agents.state.case_de`) :
    # nécessaire ici (contrairement aux autres nœuds, qui ne font que lire `case`) puisque
    # `_appliquer_age_usufruitier` appelle `.model_copy()` dessus.
    case_entree = case_de(state)
    case = construire_family_graph(case_entree)
    defunt = state["defunt"]
    as_of = as_of_de(state)
    iterations = state.get("iterations_elicitor", 0)

    constats_age = [c for c in detecter(case, defunt) if c.code == "age_usufruitier" and c.bloquant]
    if constats_age and iterations < MAX_ITERATIONS:
        constat = constats_age[0]
        question = Question(
            code=constat.code,
            texte=formuler_relance(constat, llm),
            fondement_article=constat.fondement_article,
            origine="adversary",
        )
        reponse = str(interrupt(dataclasses.asdict(question)))
        age = _classer_age(reponse)
        nouvel_etat: SimulationState = {
            **state,
            "iterations_elicitor": iterations + 1,
            "historique_elicitation": (
                *state.get("historique_elicitation", ()),
                EchangeElicitation(question=question, reponse=reponse),
            ),
        }
        if age is not None:
            nouvel_etat["case"] = case_vers_json(
                _appliquer_age_usufruitier(case_entree, constat.contexte["bien"], age)
            )
        return nouvel_etat

    option_conjoint = state.get("option_conjoint")
    if option_conjoint is None and iterations < MAX_ITERATIONS:
        try:
            devolution = resoudre_devolution(case, defunt, as_of, "non_exercee", ref)
        except ConfigurationNonGeree:
            devolution = None
        if devolution is not None and len(devolution.variantes) > 1:
            conjoint_ref = next(
                h.ref for h in devolution.variantes[0].heritiers if h.lien_parente == "conjoint"
            )
            from devolu.adapters.llm.guards import valider_valeurs

            valider_valeurs([conjoint_ref])
            question = Question(
                code="option_conjoint",
                texte=llm.completion(
                    alias="fast", prompt=_GABARIT_OPTION_CONJOINT.format(conjoint=conjoint_ref)
                ),
                fondement_article=_ARTICLE_CONJOINT,
                origine="elicitor",
            )
            reponse = str(interrupt(dataclasses.asdict(question)))
            return {
                **state,
                "option_conjoint": _classer_option_conjoint(reponse),
                "iterations_elicitor": iterations + 1,
                "historique_elicitation": (
                    *state.get("historique_elicitation", ()),
                    EchangeElicitation(question=question, reponse=reponse),
                ),
            }

    # Rien à élicitier, ou borne atteinte : on avance avec l'option connue, ou avec "non_exercee"
    # pour laisser le résolveur suivant exposer l'ambiguïté restante lui-même (décision D7),
    # exactement comme le fait déjà l'API sans état.
    return {**state, "option_conjoint": option_conjoint or "non_exercee"}
