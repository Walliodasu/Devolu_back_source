"""Garde-fou de prompt LLM (`adapters/llm/guards.py`, redondant avec D5 et c'est voulu) : un corpus
de prompts réels, produits par les gabarits de `agents/nodes/adversary.py` et
`agents/nodes/elicitor.py`, ne doit jamais contenir autre chose qu'une référence opaque, un montant
ou un code d'article — jamais un prénom ni aucune autre donnée arbitraire."""

from __future__ import annotations

from datetime import date

import pytest

from devolu.adapters.llm.guards import PromptRefuse, valider_valeurs
from devolu.agents.nodes.adversary import detecter, formuler_relance
from devolu.domain.case.models import (
    Bien,
    Demembrement,
    FamilyGraph,
    LienEnfant,
    Personne,
)
from tests.helpers_llm import LLMFactice

AS_OF = date(2026, 9, 15)


def _cas_avec_tous_les_constats() -> FamilyGraph:
    """Un cas qui déclenche chacun des cinq constats de `adversary.detecter` (voir sa docstring),
    pour que le corpus de prompts couvre réellement tous les gabarits."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "marie": Personne(ref="marie", vivant=True),
        "bruno": Personne(ref="bruno", vivant=False),
    }
    liens_enfant = (
        LienEnfant(enfant="alice", parent="paul"),
        LienEnfant(enfant="bruno", parent="paul"),
    )
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete="100000",
            propre_ou_commun="commun",
        ),
        Bien(
            ref="bien2",
            proprietaire="paul",
            valeur_pleine_propriete="200000",
            demembrement=Demembrement(role_defunt="nu_proprietaire", tiers_ref="marie"),
        ),
    )
    return FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)


def test_corpus_de_prompts_reels_ne_contient_que_des_valeurs_autorisees() -> None:
    case = _cas_avec_tous_les_constats()
    constats = detecter(case, "paul")
    assert len(constats) == 5, "le cas de test doit déclencher les cinq constats connus"

    llm = LLMFactice()
    for constat in constats:
        formuler_relance(constat, llm)

    assert llm.prompts, "aucun prompt n'a été produit : le corpus serait vide"
    # `formuler_relance` n'a levé aucun `PromptRefuse` pour les cinq constats (sinon la boucle
    # ci-dessus aurait échoué) : on revérifie ici explicitement chaque valeur interpolée, le
    # garde-fou portant sur elles et jamais sur le gabarit déjà assemblé (voir `guards.py`).
    for constat in constats:
        valider_valeurs([constat.fondement_article, *constat.contexte.values()])


def test_un_prenom_est_refuse() -> None:
    with pytest.raises(PromptRefuse):
        valider_valeurs(["Jean"])


def test_un_nom_compose_est_refuse() -> None:
    with pytest.raises(PromptRefuse):
        valider_valeurs(["Marie-Louise"])


def test_une_reference_opaque_est_autorisee() -> None:
    valider_valeurs(["paul", "bien1", "marie"])


def test_un_montant_est_autorise() -> None:
    valider_valeurs(["100000", "31 388,70 €", "0"])


def test_un_code_article_est_autorise() -> None:
    valider_valeurs(["CGI art. 784", "C. civ. art. 757", "C. civ. art. 669"])
