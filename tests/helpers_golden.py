"""Convertit un cas du jeu de référence (`eval.schema.EntreeCas`, phase P1) en objets du domaine
(`FamilyGraph`, phase P2) — pour rejouer les 9 cas contre les résolveurs réels (R1 à partir de la
phase P4) plutôt que de ne les valider qu'au niveau du schéma.

Ce module n'est PAS un fichier de tests (aucune fonction `test_*`) : c'est un utilitaire partagé,
importé par les suites qui en ont besoin.
"""

from __future__ import annotations

from pathlib import Path

from eval.schema import CasEval, EntreeCas

from devolu.domain.case.models import FamilyGraph, LienConjoint, LienEnfant, LienPacs, Personne

RACINE_CAS = Path(__file__).parent.parent / "eval" / "cases"


def charger_cas(id_cas: str) -> CasEval:
    chemin = RACINE_CAS / f"{id_cas}.json"
    return CasEval.model_validate_json(chemin.read_text(encoding="utf-8"))


def construire_family_graph(entree: EntreeCas) -> FamilyGraph:
    """Ne reprend que ce que `domain.case.models.FamilyGraph` sait représenter aujourd'hui
    (personnes, liens enfant/conjoint) — les biens, donations et contrats de `EntreeCas` servent
    R2/R3 (phase P5), pas R1."""
    personnes = {
        p.ref: Personne(ref=p.ref, vivant=p.vivant, handicap=p.handicap)
        for p in entree.famille.personnes
    }
    liens_enfant = tuple(
        LienEnfant(enfant=lien.enfant, parent=lien.parent) for lien in entree.famille.liens_enfant
    )
    liens_conjoint = tuple(
        LienConjoint(epoux_a=lien.epoux_a, epoux_b=lien.epoux_b, regime=lien.regime)
        for lien in entree.famille.liens_conjoint
    )
    return FamilyGraph(
        personnes=personnes, liens_enfant=liens_enfant, liens_conjoint=liens_conjoint
    )


def ajouter_pacs(g: FamilyGraph, partenaire_a: str, partenaire_b: str) -> FamilyGraph:
    """`EntreeCas` (P1) ne modélise pas encore le PACS : construit un nouveau graphe avec le lien
    ajouté, pour les tests qui en ont besoin (`FamilyGraph` est immuable, décision D1)."""
    return FamilyGraph(
        personnes=g.personnes,
        liens_enfant=g.liens_enfant,
        liens_conjoint=g.liens_conjoint,
        liens_pacs=(*g.liens_pacs, LienPacs(partenaire_a=partenaire_a, partenaire_b=partenaire_b)),
    )
