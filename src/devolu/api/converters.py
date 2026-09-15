"""Convertit `api.schemas.entree.SimulationRequest` (la frontière HTTP) en
`domain.case.models.FamilyGraph` (le domaine pur) — le seul endroit de la couche API qui connaît
les deux mondes. Les routeurs n'importent jamais `domain.case.models` directement pour construire
un graphe ; ils passent par `construire_family_graph`.
"""

from __future__ import annotations

from devolu.api.schemas import entree
from devolu.domain.case import models as domaine


def construire_family_graph(requete: entree.SimulationRequest) -> domaine.FamilyGraph:
    personnes = {
        p.ref: domaine.Personne(
            ref=p.ref, vivant=p.vivant, date_naissance=p.date_naissance, handicap=p.handicap
        )
        for p in requete.famille.personnes
    }
    liens_enfant = tuple(
        domaine.LienEnfant(enfant=lien.enfant, parent=lien.parent)
        for lien in requete.famille.liens_enfant
    )
    liens_conjoint = tuple(
        domaine.LienConjoint(epoux_a=lien.epoux_a, epoux_b=lien.epoux_b, regime=lien.regime)
        for lien in requete.famille.liens_conjoint
    )
    liens_pacs = tuple(
        domaine.LienPacs(partenaire_a=lien.partenaire_a, partenaire_b=lien.partenaire_b)
        for lien in requete.famille.liens_pacs
    )
    biens = tuple(
        domaine.Bien(
            ref=b.ref,
            proprietaire=b.proprietaire,
            valeur_pleine_propriete=b.valeur_pleine_propriete,
            propre_ou_commun=b.propre_ou_commun,
            demembrement=(
                domaine.Demembrement(
                    role_defunt=b.demembrement.role_defunt,
                    tiers_ref=b.demembrement.tiers_ref,
                    age_usufruitier=b.demembrement.age_usufruitier,
                )
                if b.demembrement is not None
                else None
            ),
        )
        for b in requete.biens
    )
    donations = tuple(
        domaine.Donation(
            ref=d.ref,
            consentie_par=d.consentie_par,
            consentie_a=d.consentie_a,
            date=d.date,
            montant=d.montant,
        )
        for d in requete.donations
    )
    legs = tuple(
        domaine.Legs(consenti_par=lg.consenti_par, consenti_a=lg.consenti_a, montant=lg.montant)
        for lg in requete.legs
    )
    contrats = tuple(
        domaine.Contrat(
            ref=c.ref,
            souscripteur=c.souscripteur,
            primes=tuple(
                domaine.Prime(
                    ref=p.ref,
                    montant=p.montant,
                    date_versement=p.date_versement,
                    age_souscripteur_au_versement=p.age_souscripteur_au_versement,
                )
                for p in c.primes
            ),
            beneficiaires=tuple(c.beneficiaires),
        )
        for c in requete.contrats
    )
    return domaine.FamilyGraph(
        personnes=personnes,
        liens_enfant=liens_enfant,
        liens_conjoint=liens_conjoint,
        liens_pacs=liens_pacs,
        biens=biens,
        donations=donations,
        legs=legs,
        contrats=contrats,
    )
