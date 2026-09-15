"""R3 — invariants vérifiés par hypothesis sur des successions générées aléatoirement (un seul
bien, un enfant unique, valeur variable) : jamais de droits négatifs, jamais un enfant taxé sur
plus que ce qu'il reçoit, toujours arrondi au centime, toujours croissant avec la part reçue, et le
conjoint toujours exonéré quel que soit le montant.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from hypothesis import given, settings
from hypothesis import strategies as st

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import Bien, FamilyGraph, LienConjoint, LienEnfant, Personne
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import calculer_droits

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()


def _graphe_enfant_unique(valeur: Decimal) -> FamilyGraph:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=valeur),)
    return FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)


def _droits_alice(valeur: Decimal) -> Decimal:
    graphe = _graphe_enfant_unique(valeur)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    liquidation = liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)
    fiscalite = calculer_droits(
        graphe, "paul", AS_OF, REFERENTIEL, devolution.variantes[0], liquidation
    )
    (alice,) = fiscalite.par_heritier
    return alice.droits_dus


_VALEURS = st.decimals(min_value="0", max_value="5000000", places=2).map(Decimal)


@given(valeur=_VALEURS)
@settings(max_examples=200)
def test_droits_jamais_negatifs(valeur: Decimal) -> None:
    assert _droits_alice(valeur) >= 0


@given(valeur=_VALEURS)
@settings(max_examples=200)
def test_part_taxable_jamais_superieure_a_la_part_brute(valeur: Decimal) -> None:
    graphe = _graphe_enfant_unique(valeur)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    liquidation = liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)
    fiscalite = calculer_droits(
        graphe, "paul", AS_OF, REFERENTIEL, devolution.variantes[0], liquidation
    )
    (alice,) = fiscalite.par_heritier
    assert alice.part_taxable <= alice.part_brute


@given(valeur=_VALEURS)
@settings(max_examples=200)
def test_droits_toujours_arrondis_au_centime(valeur: Decimal) -> None:
    droits = _droits_alice(valeur)
    assert droits == droits.quantize(Decimal("0.01"))


@given(
    valeur_basse=st.decimals(min_value="0", max_value="2000000", places=2).map(Decimal),
    supplement=st.decimals(min_value="0", max_value="2000000", places=2).map(Decimal),
)
@settings(max_examples=200)
def test_droits_croissants_avec_la_part_recue(valeur_basse: Decimal, supplement: Decimal) -> None:
    """Le barème est progressif (art. 777) : recevoir plus ne peut jamais réduire les droits dus,
    à abattement et lien de parenté inchangés."""
    valeur_haute = valeur_basse + supplement
    assert _droits_alice(valeur_haute) >= _droits_alice(valeur_basse)


def _graphe_conjoint_seul(valeur: Decimal, regime: str) -> FamilyGraph:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "claire": Personne(ref="claire", vivant=True),
    }
    liens_enfant = (
        LienEnfant(enfant="alice", parent="paul"),
        LienEnfant(enfant="alice", parent="claire"),
    )
    liens_conjoint = (LienConjoint(epoux_a="paul", epoux_b="claire", regime=regime),)
    propre_ou_commun = "commun" if regime == "communaute_reduite_acquets" else "propre"
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete=valeur,
            propre_ou_commun=propre_ou_commun,
        ),
    )
    return FamilyGraph(
        personnes=personnes, liens_enfant=liens_enfant, liens_conjoint=liens_conjoint, biens=biens
    )


@given(
    valeur=st.decimals(min_value="0", max_value="5000000", places=2).map(Decimal),
    regime=st.sampled_from(["communaute_reduite_acquets", "separation_de_biens"]),
)
@settings(max_examples=200)
def test_conjoint_toujours_exonere_quel_que_soit_le_montant(valeur: Decimal, regime: str) -> None:
    graphe = _graphe_conjoint_seul(valeur, regime)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "quart_pp", REFERENTIEL)
    liquidation = liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)
    fiscalite = calculer_droits(
        graphe, "paul", AS_OF, REFERENTIEL, devolution.variantes[0], liquidation
    )
    claire = next(dh for dh in fiscalite.par_heritier if dh.heritier_ref == "claire")
    assert claire.droits_dus == 0
    assert claire.part_taxable == 0
