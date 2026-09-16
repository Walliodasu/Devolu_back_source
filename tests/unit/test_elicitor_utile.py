"""La NFR « aucune question inutile », rendue testable (voir ADR-008) : pour chaque question posée
par l'élicitor, rejouer le calcul avec deux valeurs plausibles de la réponse doit changer le total
des droits — sinon la question n'avait aucune raison d'être posée.

Deux questions couvertes, les deux seules qui bouclent réellement (voir `agents/nodes/elicitor.py`,
docstring) : l'âge de l'usufruitier (art. 669) et l'option du conjoint survivant (art. 757, D7).
"""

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
    LienConjoint,
    LienEnfant,
    Personne,
    SimulationRequest,
)
from tests.helpers_llm import LLMFactice

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()


def _graphe() -> object:
    return construire_graphe(REFERENTIEL, LLMFactice(), MemorySaver())


def _total_apres_reponse_age(reponse_age: str, thread_id: str) -> object:
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="alice", vivant=True),
                Personne(ref="marie", vivant=True),
            ],
            liens_enfant=[LienEnfant(enfant="alice", parent="paul")],
        ),
        biens=[
            Bien(
                ref="bien1",
                proprietaire="paul",
                valeur_pleine_propriete="500000",
                demembrement=Demembrement(role_defunt="nu_proprietaire", tiers_ref="marie"),
            )
        ],
    )
    graphe = _graphe()
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": thread_id}}

    resultat = graphe.invoke(etat, config)
    assert resultat["__interrupt__"][0].value["code"] == "age_usufruitier"
    resultat = graphe.invoke(Command(resume=reponse_age), config)
    # Les constats de silence (aucune donation, aucun contrat) suivent : on les acquitte pour
    # atteindre la fiscalité finale, sans qu'ils n'affectent le total (voir leur propre test).
    while resultat.get("__interrupt__"):
        resultat = graphe.invoke(Command(resume="non"), config)
    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None
    return fiscalite.total


def test_reponse_age_usufruitier_change_les_droits_dus() -> None:
    total_60_ans = _total_apres_reponse_age("60 ans", "elicitor-utile-age-60")
    total_90_ans = _total_apres_reponse_age("90 ans", "elicitor-utile-age-90")

    assert total_60_ans != total_90_ans, (
        "la quotité de nue-propriété (art. 669) diffère fortement entre 60 et 90 ans révolus : "
        "si le total des droits ne change pas, la question posée à l'utilisateur ne sert à rien"
    )


def _total_apres_reponse_conjoint(reponse: str, thread_id: str) -> object:
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="claire", vivant=True),
                Personne(ref="alice", vivant=True),
            ],
            liens_enfant=[
                LienEnfant(enfant="alice", parent="paul"),
                LienEnfant(enfant="alice", parent="claire"),
            ],
            liens_conjoint=[
                LienConjoint(epoux_a="paul", epoux_b="claire", regime="separation_de_biens")
            ],
        ),
        biens=[Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete="500000")],
    )
    graphe = _graphe()
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    config = {"configurable": {"thread_id": thread_id}}

    resultat = graphe.invoke(etat, config)
    assert resultat["__interrupt__"][0].value["code"] == "option_conjoint"
    resultat = graphe.invoke(Command(resume=reponse), config)
    while resultat.get("__interrupt__"):
        resultat = graphe.invoke(Command(resume="non"), config)
    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None
    return fiscalite.total


def test_reponse_option_conjoint_change_les_droits_dus() -> None:
    total_quart_pp = _total_apres_reponse_conjoint(
        "le quart en pleine propriété", "elicitor-utile-quart"
    )
    total_usufruit = _total_apres_reponse_conjoint(
        "la totalité en usufruit", "elicitor-utile-usufruit"
    )

    assert total_quart_pp != total_usufruit, (
        "l'option du conjoint (art. 757, D7) répartit différemment la succession selon le choix : "
        "si le total des droits ne change pas, la question posée ne sert à rien"
    )
