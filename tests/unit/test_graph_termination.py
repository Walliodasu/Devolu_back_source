"""Garantie de terminaison du graphe (`agents/graph.py`) — trouvé lors de la vérification
indépendante de P6 : le constat `"regime_matrimonial"` (`agents/nodes/adversary.py`) était classé
`bloquant=True`, alors qu'aucun nœud ne sait jamais le reboucler (voir la docstring du module
`adversary.py` sur les deux catégories de constat). `_route_apres_adversary` (`agents/graph.py`)
reboucle vers `elicitor` tant qu'un constat bloquant subsiste ; comme l'élicitor ne fait rien pour
ce constat et n'incrémente donc jamais `iterations_elicitor` dans ce cas, la borne de terminaison
ne progressait jamais — le graphe tournait indéfiniment (`elicitor → devolution → liquidation →
fiscal → adversary → elicitor → ...`) jusqu'à ce que LangGraph lève `GraphRecursionError`, jamais
rattrapée par `api.routers.conversation._flux` (qui ne catch que `ConfigurationNonGeree` et
`DomainError`) alors que le flux SSE avait déjà démarré.

Corrigé en classant ce constat `bloquant=False` (un constat de silence, posé une fois par l'agent
adverse, jamais reboucle) : ce test rejoue exactement le cas qui bouclait indéfiniment avant le
correctif, avec des réponses qui ne se laissent jamais classer (`_classer_age` renvoie toujours
`None` sur du charabia), et vérifie que le graphe termine tout de même en un nombre borné
d'allers-retours."""

from __future__ import annotations

from datetime import date

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.agents.graph import construire_graphe
from devolu.agents.state import etat_initial, fiscalite_de
from devolu.api.schemas.entree import (
    ArbreFamilial,
    Bien,
    Demembrement,
    LienEnfant,
    Personne,
    SimulationRequest,
)
from tests.helpers_llm import LLMFactice

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()

# Une marge large sur le nombre d'allers-retours client attendu : deux boucles bornées à
# `MAX_ITERATIONS=2` chacune (élicitor, agent adverse) plus le citateur, jamais plus qu'une
# poignée d'échanges même dans le pire cas.
_MAX_ALLERS_RETOURS_CLIENT = 10


def test_regime_matrimonial_seul_ne_boucle_pas_indefiniment() -> None:
    """Un bien commun sans aucun conjoint enregistré (le seul fait qui déclenchait le constat
    `regime_matrimonial`) et rien d'autre de bloquant : avant le correctif, ce cas précis ne
    posait plus aucune question après avoir épuisé les constats de silence, mais continuait de
    reboucler `adversary → elicitor` en interne sans jamais rendre la main — un
    `GraphRecursionError` en sortait après quelques secondes, jamais un `termine=True`."""
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="alice", vivant=True),
            ],
            liens_enfant=[LienEnfant(enfant="alice", parent="paul")],
        ),
        biens=[
            Bien(
                ref="bien_commun",
                proprietaire="paul",
                valeur_pleine_propriete="100000",
                propre_ou_commun="commun",
            )
        ],
    )
    graphe = construire_graphe(REFERENTIEL, LLMFactice(), MemorySaver())
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": "termination-regime-seul"}}

    resultat = graphe.invoke(etat, config)
    allers_retours = 1
    while resultat.get("__interrupt__"):
        assert allers_retours < _MAX_ALLERS_RETOURS_CLIENT, (
            f"le graphe n'a pas terminé après {allers_retours} allers-retours — régression du "
            "bug de non-terminaison sur le constat regime_matrimonial"
        )
        resultat = graphe.invoke(Command(resume="charabia qui ne se classe jamais"), config)
        allers_retours += 1

    assert resultat.get("termine") is True
    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None
    # Un seul avertissement pour le régime manquant, jamais un par passage dans la boucle interne
    # (deuxième bug trouvé au passage, corrigé par `agents.graph._ajouter_avertissement`).
    avertissements = resultat.get("avertissements", ())
    messages_regime = [a for a in avertissements if "régime matrimonial" in a]
    assert len(messages_regime) == 1, (
        f"l'avertissement sur le régime matrimonial est dupliqué : {avertissements!r}"
    )


def test_cinq_constats_simultanes_avec_reponses_inclassables_termine() -> None:
    """Les cinq constats de `adversary.detecter` à la fois (bien commun sans régime, démembrement
    sans âge, aucune donation, aucun contrat, souche décédée sans descendance), avec des réponses
    qui ne se laissent jamais classer : le graphe doit terminer, jamais planter ni tourner sans
    fin, quel que soit l'ordre dans lequel les boucles bornées s'épuisent."""
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="alice", vivant=True),
                Personne(ref="marie", vivant=True),
                Personne(ref="jean", vivant=False),
            ],
            liens_enfant=[
                LienEnfant(enfant="alice", parent="paul"),
                LienEnfant(enfant="paul", parent="jean"),
            ],
        ),
        biens=[
            Bien(
                ref="bien_commun",
                proprietaire="paul",
                valeur_pleine_propriete="100000",
                propre_ou_commun="commun",
            ),
            Bien(
                ref="bien_demembre",
                proprietaire="paul",
                valeur_pleine_propriete="200000",
                demembrement=Demembrement(role_defunt="nu_proprietaire", tiers_ref="marie"),
            ),
        ],
    )
    graphe = construire_graphe(REFERENTIEL, LLMFactice(), MemorySaver())
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": "termination-cinq-constats"}}

    resultat = graphe.invoke(etat, config)
    allers_retours = 1
    while resultat.get("__interrupt__"):
        assert allers_retours < _MAX_ALLERS_RETOURS_CLIENT, (
            f"le graphe n'a pas terminé après {allers_retours} allers-retours"
        )
        resultat = graphe.invoke(Command(resume="???"), config)
        allers_retours += 1

    assert resultat.get("termine") is True


def test_constats_de_silence_au_dela_du_budget_sont_actes_pas_perdus() -> None:
    """Deuxième bug trouvé au même endroit (vérification indépendante P6) : avec plus de
    constats de silence simultanés que `adversary.MAX_ITERATIONS` (2) n'en pose de façon
    interactive, le constat en trop n'était ni posé, ni acté en avertissement — silencieusement
    perdu, à l'encontre de CLAUDE.md (« une configuration non couverte est signalée, jamais
    approximée »). Ce cas a trois constats de silence à la fois : `aucune_donation`,
    `aucun_contrat_assurance_vie`, et `souche_sans_descendance` (marc, enfant prédécédé de paul,
    sans descendance renseignée) — le troisième doit apparaître dans `avertissements` sans jamais
    avoir été posé comme question."""
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="alice", vivant=True),
                Personne(ref="marc", vivant=False),
            ],
            liens_enfant=[
                LienEnfant(enfant="alice", parent="paul"),
                LienEnfant(enfant="marc", parent="paul"),
            ],
        ),
        biens=[Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete="100000")],
    )
    graphe = construire_graphe(REFERENTIEL, LLMFactice(), MemorySaver())
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": "termination-silence-au-dela-du-budget"}}

    resultat = graphe.invoke(etat, config)
    codes_poses: list[str] = []
    allers_retours = 1
    while resultat.get("__interrupt__"):
        assert allers_retours < _MAX_ALLERS_RETOURS_CLIENT, (
            f"le graphe n'a pas terminé après {allers_retours} allers-retours"
        )
        codes_poses.append(resultat["__interrupt__"][0].value["code"])
        resultat = graphe.invoke(Command(resume="non"), config)
        allers_retours += 1

    assert resultat.get("termine") is True
    assert "souche_sans_descendance" not in codes_poses, (
        "seuls deux constats de silence peuvent être posés de façon interactive (MAX_ITERATIONS)"
    )
    avertissements = resultat.get("avertissements", ())
    assert any("marc" in a and "enfant" in a for a in avertissements), (
        f"le constat souche_sans_descendance, jamais posé faute de budget, doit tout de même "
        f"apparaître comme avertissement : {avertissements!r}"
    )
