"""`eval.baselines.recit.decrire_cas` est le seul point de contact entre un cas du jeu de référence
et les baselines LLM (`llm_seul.py`, `rag_vectoriel.py`) : si ce récit omettait un fait du cas —
une donation, un legs, l'option du conjoint — la baseline échouerait pour une raison qui n'a rien
à voir avec la thèse à démontrer (« le LLM seul se trompe même quand on lui dit tout »). Ce test
vérifie donc, sur de vrais cas du jeu de référence, que chaque catégorie de fait présente dans
`EntreeCas` atterrit bien dans le texte produit — pas seulement que la fonction ne lève pas.
"""

from __future__ import annotations

from eval.baselines.recit import decrire_cas
from eval.harness import charger_cas


def _cas(id_cas: str):
    for cas in charger_cas():
        if cas.id == id_cas:
            return cas
    raise AssertionError(f"cas {id_cas!r} introuvable dans eval/cases/")


def test_le_recit_du_cas_socle_mentionne_defunt_et_conjoint_et_bien() -> None:
    cas = _cas("01-socle")

    recit = decrire_cas(cas.entree)

    assert "paul" in recit
    assert "décédé" in recit
    assert "claire" in recit
    assert "communaute_reduite_acquets" in recit
    assert "alice" in recit
    assert "bruno" in recit
    assert "enfant de paul" in recit
    assert "1000000" in recit


def test_le_recit_omet_le_defunt_de_la_liste_des_personnes_mais_le_cite_en_tete() -> None:
    cas = _cas("01-socle")

    recit = decrire_cas(cas.entree)
    lignes = recit.splitlines()

    # Le défunt ouvre le récit ("X est décédé(e) le ...") mais n'est jamais redécrit ensuite comme
    # une personne de la famille ("paul est vivant(e)/décédé(e) avant lui/elle") : la boucle sur
    # `famille.personnes` doit l'exclure explicitement (voir `recit.py`, `if personne.ref ==
    # entree.defunt: continue`).
    assert lignes[0].startswith("paul est décédé(e) le")
    assert not any(
        "paul est vivant(e)" in ligne or "paul est décédé(e) avant" in ligne for ligne in lignes
    )


def test_le_recit_du_cas_bel_enfant_mentionne_le_legs_et_lien_hors_dévolution() -> None:
    cas = _cas("12-bel-enfant")

    recit = decrire_cas(cas.entree)

    assert "theo" in recit
    assert "légué" in recit
    assert "50000" in recit
    # Le régime matrimonial (séparation de biens) fait partie du récit, même sans bien commun.
    assert "separation_de_biens" in recit


def test_le_recit_du_cas_assurance_vie_mentionne_le_contrat_et_la_prime() -> None:
    cas = _cas("09-assurance-vie-eclatee")

    recit = decrire_cas(cas.entree)

    assert "assurance-vie" in recit
    assert "prime" in recit.lower()


def test_le_recit_mentionne_l_option_du_conjoint_quand_elle_est_pertinente() -> None:
    cas = _cas("01-socle")  # option_conjoint == "quart_pp"

    recit = decrire_cas(cas.entree)

    assert "quart_pp" in recit


def test_le_recit_ne_mentionne_pas_d_option_sans_objet() -> None:
    cas = _cas("12-bel-enfant")  # option_conjoint == "sans_objet"

    recit = decrire_cas(cas.entree)

    assert "sans_objet" not in recit
