"""Assurance-vie — art. 990 I (primes avant 70 ans) et art. 757 B (primes après 70 ans),
décision D6 : hors succession, deux régimes fiscaux distincts jamais confondus (voir
`docs/referentiel-articles.md`). Le cas 09 du jeu de référence (`tests/eval/test_golden_set.py`)
couvre un contrat qui combine les deux régimes ; ce fichier couvre les régimes séparément et
quelques configurations que le jeu de référence n'illustre pas (plusieurs bénéficiaires, primes
100 % après 70 ans).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import (
    Bien,
    Contrat,
    FamilyGraph,
    Legs,
    LienConjoint,
    LienEnfant,
    Personne,
    Prime,
)
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import calculer_droits

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()


def _graphe(*personnes_supplementaires: str) -> FamilyGraph:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        **{ref: Personne(ref=ref, vivant=True) for ref in personnes_supplementaires},
    }
    return FamilyGraph(personnes=personnes)


def test_990i_sous_labattement_ne_produit_aucun_droit() -> None:
    """152 500 € d'abattement par bénéficiaire (art. 990 I) : une prime qui ne le dépasse pas
    n'est taxée à aucun taux, même si le bénéficiaire n'a aucun lien de parenté avec l'assuré."""
    graphe = _graphe("marie")
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("150000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=60,
            ),
        ),
        beneficiaires=("marie",),
    )
    graphe = FamilyGraph(personnes=graphe.personnes, contrats=(contrat,))
    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    (marie,) = fiscalite.par_heritier
    assert marie.droits_dus == Decimal("0")
    assert marie.part_taxable == Decimal("0")


def test_990i_taux_31_25_pourcent_au_dela_de_700000() -> None:
    """Art. 990 I : 20 % jusqu'à 700 000 € de part taxable, 31,25 % au-delà — vérifié
    Légifrance (`docs/referentiel-articles.md`, ligne 41)."""
    graphe = _graphe("marie")
    # Part taxable = 1 000 000 - 152 500 = 847 500 € ; 700 000 € à 20 %, 147 500 € à 31,25 %.
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("1000000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=50,
            ),
        ),
        beneficiaires=("marie",),
    )
    graphe = FamilyGraph(personnes=graphe.personnes, contrats=(contrat,))
    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    (marie,) = fiscalite.par_heritier
    attendu = Decimal("700000") * Decimal("0.20") + Decimal("147500") * Decimal("0.3125")
    assert marie.droits_dus == attendu.quantize(Decimal("0.01"))


def test_757b_pur_sans_990i_rejoint_le_regime_successoral_ordinaire() -> None:
    """Un contrat alimenté uniquement après 70 ans relève exclusivement de l'art. 757 B :
    l'excédent sur l'abattement global (30 500 €) rejoint le régime successoral ordinaire du
    bénéficiaire (ici « autre », non-parent, 60 % dès le premier euro)."""
    graphe = _graphe("marie")
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("100000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=75,
            ),
        ),
        beneficiaires=("marie",),
    )
    graphe = FamilyGraph(personnes=graphe.personnes, contrats=(contrat,))
    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    (marie,) = fiscalite.par_heritier
    # 100 000 - 30 500 (abattement 757 B) = 69 500 € rejoignent le régime successoral ordinaire de
    # marie (non-parent) : encore net de l'abattement résiduel de l'art. 788 (1 594 €), puis taxés
    # à 60 % dès le premier euro (bareme_non_parents).
    assiette = Decimal("69500") - Decimal("1594")
    assert marie.droits_dus == (assiette * Decimal("0.60")).quantize(Decimal("0.01"))


def test_repartition_egale_entre_plusieurs_beneficiaires() -> None:
    """Limite POC documentée dans `eval/schema.py` (`Contrat.beneficiaires`) : répartition égale,
    aucune quote-part explicite par bénéficiaire."""
    graphe = _graphe("marie", "julien")
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("200000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=60,
            ),
        ),
        beneficiaires=("marie", "julien"),
    )
    graphe = FamilyGraph(personnes=graphe.personnes, contrats=(contrat,))
    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    parts = {dh.heritier_ref: dh.part_brute for dh in fiscalite.par_heritier}
    assert parts == {"marie": Decimal("100000"), "julien": Decimal("100000")}


def test_enfant_beneficiaire_990i_classifie_correctement() -> None:
    """`classifier_lien_parente` doit reconnaître un enfant du souscripteur même quand la
    transmission passe par l'assurance-vie, pas la dévolution civile — nécessaire pour que la
    fraction 757 B (le cas échéant) trouve le bon abattement/barème successoral."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("50000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=75,
            ),
        ),
        beneficiaires=("alice",),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, contrats=(contrat,))
    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    (alice,) = fiscalite.par_heritier
    # 50 000 - 30 500 (abattement 757 B) = 19 500 € rejoignent le régime successoral d'alice
    # (enfant, abattement 100 000 € jamais entamé ici) : entièrement absorbés, aucun droit.
    assert alice.droits_dus == Decimal("0")


def test_beneficiaire_757b_et_succession_civile_signale_plutot_que_double_compter() -> None:
    """Correctif ROUGE (vérification indépendante, phase L5) : un même bénéficiaire qui reçoit à
    la fois par la succession civile et par l'excédent de l'art. 757 B se voyait accorder DEUX
    abattements pleins de 100 000 € au lieu d'un seul — l'excédent 757 B rejoint pourtant le même
    régime successoral (« ajouté aux autres biens du défunt »), donc le même abattement. Faute
    d'un partage d'abattement implémenté, le moteur doit signaler cette configuration plutôt que
    sous-évaluer silencieusement les droits dus (constaté : 20 000,00 € de moins que le montant
    réel sur le scénario qui a révélé le défaut)."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=Decimal("200000")),)
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("130500"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=75,
            ),
        ),
        beneficiaires=("alice",),
    )
    graphe = FamilyGraph(
        personnes=personnes, liens_enfant=liens_enfant, biens=biens, contrats=(contrat,)
    )
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    variante = devolution.variantes[0]
    liquidation = liquider(graphe, "paul", variante, AS_OF, REFERENTIEL)

    with pytest.raises(ConfigurationNonGeree):
        calculer_droits(graphe, "paul", AS_OF, REFERENTIEL, variante, liquidation)


def test_prime_757b_sous_labattement_ne_declenche_pas_le_garde_fou() -> None:
    """Correctif à la vérification indépendante du correctif ROUGE précédent (deuxième passe,
    phase L5) : une prime versée après 70 ans qui ne dépasse pas l'abattement de 30 500 € (art.
    757 B) ne consomme rien du régime successoral ordinaire — combinée à une part civile normale,
    ce n'est PAS une collision et ne doit pas lever `ConfigurationNonGeree`. La première version du
    garde-fou enregistrait le canal 757 B dès qu'une prime existait après 70 ans, sans regarder si
    sa fraction taxable était réellement non nulle, et bloquait donc à tort ce cas pourtant
    parfaitement calculable."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=Decimal("200000")),)
    contrat = Contrat(
        ref="c1",
        souscripteur="paul",
        primes=(
            Prime(
                ref="p1",
                montant=Decimal("10000"),
                date_versement=AS_OF,
                age_souscripteur_au_versement=75,
            ),
        ),
        beneficiaires=("alice",),
    )
    graphe = FamilyGraph(
        personnes=personnes, liens_enfant=liens_enfant, biens=biens, contrats=(contrat,)
    )
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    variante = devolution.variantes[0]
    liquidation = liquider(graphe, "paul", variante, AS_OF, REFERENTIEL)

    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL, variante, liquidation)
    total_par_ref: dict[str, Decimal] = {}
    for dh in fiscalite.par_heritier:
        total_par_ref[dh.heritier_ref] = total_par_ref.get(dh.heritier_ref, Decimal("0")) + (
            dh.droits_dus
        )
    # 10 000 € < 30 500 € d'abattement 757 B : rien ne rejoint le régime successoral ordinaire.
    # Seule la part civile (200 000 - 100 000 abattement = 100 000 € taxable) est due.
    assert total_par_ref["alice"] == Decimal("18194.35")


def test_conjoint_multi_canal_exonere_ne_declenche_pas_le_garde_fou() -> None:
    """Un conjoint exonéré (art. 796-0 bis) ne consomme aucun abattement quel que soit le nombre
    de canaux par lesquels il reçoit — recevoir à la fois par la succession civile et par un legs
    est un scénario de planification successorale ordinaire, pas une collision d'abattement."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "marie": Personne(ref="marie", vivant=True),
    }
    liens_enfant = (
        LienEnfant(enfant="alice", parent="paul"),
        LienEnfant(enfant="alice", parent="marie"),
    )
    liens_conjoint = (LienConjoint(epoux_a="paul", epoux_b="marie", regime="separation_de_biens"),)
    biens = (Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=Decimal("200000")),)
    legs = (Legs(consenti_par="paul", consenti_a="marie", montant=Decimal("50000")),)
    graphe = FamilyGraph(
        personnes=personnes,
        liens_enfant=liens_enfant,
        liens_conjoint=liens_conjoint,
        biens=biens,
        legs=legs,
    )
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "quart_pp", REFERENTIEL)
    variante = devolution.variantes[0]
    liquidation = liquider(graphe, "paul", variante, AS_OF, REFERENTIEL)

    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL, variante, liquidation)
    marie = [dh for dh in fiscalite.par_heritier if dh.heritier_ref == "marie"]
    assert len(marie) == 2  # succession civile + legs, tous deux exonérés
    assert all(dh.droits_dus == 0 for dh in marie)
