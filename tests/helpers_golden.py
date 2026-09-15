"""Convertit un cas du jeu de référence (`eval.schema.EntreeCas`, phase P1) en objets du domaine
(`FamilyGraph`, phase P2) — pour rejouer les 9 cas contre les résolveurs réels (R1 à partir de la
phase P4) plutôt que de ne les valider qu'au niveau du schéma.

Ce module n'est PAS un fichier de tests (aucune fonction `test_*`) : c'est un utilitaire partagé,
importé par les suites qui en ont besoin.
"""

from __future__ import annotations

from pathlib import Path

from eval.schema import CasEval, EntreeCas

from devolu.domain.case.models import (
    Bien,
    Contrat,
    Demembrement,
    Donation,
    FamilyGraph,
    Legs,
    LienConjoint,
    LienEnfant,
    LienPacs,
    Personne,
    Prime,
)

RACINE_CAS = Path(__file__).parent.parent / "eval" / "cases"


def charger_cas(id_cas: str) -> CasEval:
    chemin = RACINE_CAS / f"{id_cas}.json"
    return CasEval.model_validate_json(chemin.read_text(encoding="utf-8"))


def construire_family_graph(entree: EntreeCas) -> FamilyGraph:
    """Convertit l'intégralité d'un `EntreeCas` (schéma indépendant de P1) en `FamilyGraph`
    (domaine pur de P2) — personnes, liens, biens, donations, legs et contrats, pour rejouer un
    cas du jeu de référence contre R1, R2 et R3."""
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
    biens = tuple(
        Bien(
            ref=b.ref,
            proprietaire=b.proprietaire,
            valeur_pleine_propriete=b.valeur_pleine_propriete,
            propre_ou_commun=b.propre_ou_commun,
            demembrement=(
                Demembrement(
                    role_defunt=b.demembrement.role_defunt,
                    tiers_ref=b.demembrement.tiers_ref,
                    age_usufruitier=b.demembrement.age_usufruitier_a_la_reference,
                )
                if b.demembrement is not None
                else None
            ),
        )
        for b in entree.biens
    )
    donations = tuple(
        Donation(
            ref=d.ref,
            consentie_par=d.consentie_par,
            consentie_a=d.consentie_a,
            date=d.date,
            montant=d.montant,
        )
        for d in entree.donations
    )
    legs = tuple(
        Legs(consenti_par=lg.consenti_par, consenti_a=lg.consenti_a, montant=lg.montant)
        for lg in entree.legs
    )
    contrats = tuple(
        Contrat(
            ref=c.ref,
            souscripteur=c.souscripteur,
            primes=tuple(
                Prime(
                    ref=p.ref,
                    montant=p.montant,
                    date_versement=p.date_versement,
                    age_souscripteur_au_versement=p.age_souscripteur_au_versement,
                )
                for p in c.primes
            ),
            beneficiaires=tuple(c.beneficiaires),
        )
        for c in entree.contrats
    )
    return FamilyGraph(
        personnes=personnes,
        liens_enfant=liens_enfant,
        liens_conjoint=liens_conjoint,
        biens=biens,
        donations=donations,
        legs=legs,
        contrats=contrats,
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
