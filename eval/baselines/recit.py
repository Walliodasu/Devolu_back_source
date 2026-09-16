"""Convertit un `EntreeCas` en récit en langage naturel, en français — le point d'entrée commun
aux deux baselines (`llm_seul.py`, `rag_vectoriel.py`, voir `.claude/TODO.md`, L8, « le comparatif,
livrable le plus important du projet pour un recruteur »). Le pari à vérifier : un LLM auquel on
soumet la même situation en prose, sans le graphe ni le référentiel structuré de Dévolu, se trompe
silencieusement là où Dévolu calcule juste ou avoue explicitement son ignorance (NFR « aveu
d'ignorance », CLAUDE.md).

Volontairement séparé de `api.converters`/`eval.harness` (qui construisent un `FamilyGraph`) :
ce module ne produit jamais de structure, seulement du texte — la baseline ne doit avoir accès
qu'à ce qu'un utilisateur écrirait dans un chat, jamais à une représentation déjà structurée.
"""

from __future__ import annotations

from eval.schema import EntreeCas


def decrire_cas(entree: EntreeCas) -> str:
    lignes: list[str] = [f"{entree.defunt} est décédé(e) le {entree.as_of.isoformat()}."]

    for personne in entree.famille.personnes:
        if personne.ref == entree.defunt:
            continue
        etat = "vivant(e)" if personne.vivant else "décédé(e) avant lui/elle"
        age = (
            f", âgé(e) de {personne.age_a_la_reference} ans"
            if personne.age_a_la_reference is not None
            else ""
        )
        handicap = " (en situation de handicap)" if personne.handicap else ""
        lignes.append(f"{personne.ref} est {etat}{age}{handicap}.")

    for lien in entree.famille.liens_enfant:
        lignes.append(f"{lien.enfant} est un enfant de {lien.parent}.")

    for lien_conjoint in entree.famille.liens_conjoint:
        lignes.append(
            f"{lien_conjoint.epoux_a} et {lien_conjoint.epoux_b} étaient mariés sous le régime de "
            f"{lien_conjoint.regime}."
        )

    for bien in entree.biens:
        commun = " (bien commun du couple)" if bien.propre_ou_commun == "commun" else ""
        demembrement = ""
        if bien.demembrement is not None:
            demembrement = f", démembré ({bien.demembrement.role_defunt} pour le défunt"
            if bien.demembrement.tiers_ref:
                demembrement += f", l'autre partie étant {bien.demembrement.tiers_ref}"
            if bien.demembrement.age_usufruitier_a_la_reference is not None:
                demembrement += (
                    f", usufruitier âgé de {bien.demembrement.age_usufruitier_a_la_reference} ans"
                )
            demembrement += ")"
        lignes.append(
            f"Le bien {bien.ref}, appartenant à {bien.proprietaire}, vaut "
            f"{bien.valeur_pleine_propriete} euros en pleine propriété{commun}{demembrement}."
        )

    for donation in entree.donations:
        lignes.append(
            f"{donation.consentie_par} a fait une donation de {donation.montant} euros à "
            f"{donation.consentie_a} le {donation.date.isoformat()}."
        )

    for legs in entree.legs:
        lignes.append(
            f"{legs.consenti_par} a légué {legs.montant} euros à {legs.consenti_a} par testament."
        )

    for contrat in entree.contrats:
        beneficiaires = ", ".join(contrat.beneficiaires)
        lignes.append(
            f"{contrat.souscripteur} a souscrit un contrat d'assurance-vie ({contrat.ref}) au "
            f"bénéfice de {beneficiaires}."
        )
        for prime in contrat.primes:
            lignes.append(
                f"Une prime de {prime.montant} euros a été versée le "
                f"{prime.date_versement.isoformat()}, {contrat.souscripteur} étant âgé(e) de "
                f"{prime.age_souscripteur_au_versement} ans à ce moment-là."
            )

    if entree.option_conjoint != "sans_objet":
        lignes.append(f"Le conjoint survivant a opté pour : {entree.option_conjoint}.")

    return "\n".join(lignes)
