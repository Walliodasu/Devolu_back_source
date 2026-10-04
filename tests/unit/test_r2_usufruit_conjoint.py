"""R2 — valorisation de la nue-propriété des descendants quand le conjoint recueille l'usufruit de
la totalité (C. civ. art. 757, option `usufruit_total`).

Les descendants ne recueillent que la nue-propriété : part = quote-part x (1 - quotité d'usufruit),
la quotité étant lue dans le barème de l'art. 669 du CGI selon l'âge révolu du conjoint au décès
(ADR-014 : *n* ans révolus le jour même du n-ième anniversaire). Sans date de naissance du
conjoint, rien n'est deviné : `FaitManquant(code="date_naissance_conjoint")`.

Les cas sont rejoués à travers R1 -> R2 -> R3 comme `test_tracabilite._toutes_les_lignes`, à partir
du cas 01 (`tests/helpers_golden`) ou d'un graphe construit en mémoire. Les montants attendus sont
recalculés à la main en commentaire, jamais recopiés depuis une sortie du moteur.

Barème CGI art. 669 (referentiel/bareme_usufruit.yaml, `age_max_exclu` = borne exclue) :
  < 21 ans 9/10 ; < 31 8/10 ; < 41 7/10 ; < 51 6/10 ; < 61 5/10 ; < 71 4/10 ; < 81 3/10 ;
  < 91 2/10 ; 91 ans et plus 1/10.
Barème CGI art. 777, tableau I : 5 % jusqu'à 8 072 €, 10 % jusqu'à 12 109 €, 15 % jusqu'à
15 932 €, 20 % jusqu'à 552 324 €. Toutes les parts taxables ci-dessous tombent dans la tranche à
20 %, où les trois premières pèsent 8 072 x 5 % + 4 037 x 10 % + 3 823 x 15 %
= 403,60 + 403,70 + 573,45 = 1 380,75 € ; d'où droits = 1 380,75 + (taxable - 15 932) x 20 %.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import (
    Bien,
    Demembrement,
    FamilyGraph,
    LienConjoint,
    LienEnfant,
    Personne,
)
from devolu.domain.errors import ConfigurationNonGeree, FaitManquant
from devolu.domain.resolvers.r1_devolution import (
    DevolutionVariante,
    OptionConjoint,
    resoudre_devolution,
)
from devolu.domain.resolvers.r2_liquidation import Liquidation, liquider
from devolu.domain.resolvers.r3_fiscalite import DroitsHeritier, Fiscalite, calculer_droits
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref
from tests.helpers_golden import charger_cas, construire_family_graph

pytestmark = pytest.mark.usefixtures("socket_disabled")

AS_OF = date(2026, 9, 15)
_ARTICLE_669 = "CGI art. 669"


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def _graphe_cas_01(naissance_conjoint: date | None) -> tuple[FamilyGraph, Ref, date]:
    """Le cas 01 (Paul, Claire, Alice et Bruno, communauté, bien commun de 1 000 000 €), avec la
    date de naissance de Claire — ni `EntreeCas` ni `construire_family_graph` ne la portent."""
    entree = charger_cas("01-socle").entree
    assert entree.as_of == AS_OF
    graphe = construire_family_graph(entree)
    personnes = dict(graphe.personnes)
    personnes["claire"] = replace(personnes["claire"], date_naissance=naissance_conjoint)
    return replace(graphe, personnes=personnes), entree.defunt, entree.as_of


def _simuler(
    graphe: FamilyGraph,
    defunt: Ref,
    option: OptionConjoint,
    referentiel: ReferentielSnapshot,
) -> tuple[DevolutionVariante, Liquidation, Fiscalite]:
    devolution = resoudre_devolution(graphe, defunt, AS_OF, option, referentiel)
    (variante,) = devolution.variantes
    liquidation = liquider(graphe, defunt, variante, AS_OF, referentiel)
    fiscalite = calculer_droits(graphe, defunt, AS_OF, referentiel, variante, liquidation)
    return variante, liquidation, fiscalite


def _lignes_669(liquidation: Liquidation) -> list[LigneCalcul]:
    return [ligne for ligne in liquidation.lignes if ligne.article == _ARTICLE_669]


def _droits(fiscalite: Fiscalite) -> dict[Ref, DroitsHeritier]:
    return {d.heritier_ref: d for d in fiscalite.par_heritier}


def test_bareme_669_du_referentiel_sous_les_calculs_a_la_main(
    referentiel: ReferentielSnapshot,
) -> None:
    """Les quotités utilisées dans les commentaires ci-dessous, relues dans le référentiel : si
    l'une change, ce test échoue le premier."""
    ages = (60, 61, 70, 71, 80, 81, 90, 91)
    assert [referentiel.quotite_usufruit(age, AS_OF) for age in ages] == [
        Fraction(5, 10),
        Fraction(4, 10),
        Fraction(4, 10),
        Fraction(3, 10),
        Fraction(3, 10),
        Fraction(2, 10),
        Fraction(2, 10),
        Fraction(1, 10),
    ]
    assert referentiel.bareme_usufruit(AS_OF).article_code == "CGI-669"


def test_cas_01_usufruit_total_conjoint_de_70_ans(referentiel: ReferentielSnapshot) -> None:
    """Claire, née le 10 mars 1956, a 70 ans révolus au 15 septembre 2026 : usufruit 4/10,
    nue-propriété 6/10. Alice et Bruno ne sont taxés que sur la nue-propriété."""
    # Masse partageable : bien commun 1 000 000 € x 1/2 = 500 000 €.
    # Usufruit de Claire : 500 000 x 4/10 = 200 000 € ; nue-propriété 6/10 = 300 000 €.
    # Alice = Bruno : 500 000 x 1/2 x 6/10 = 150 000 €.
    # Abattement 100 000 € -> taxable 50 000 € ;
    #   droits 1 380,75 + (50 000 - 15 932) x 20 % = 1 380,75 + 6 813,60 = 8 194,35 € chacun.
    # Total : 2 x 8 194,35 = 16 388,70 € (Claire exonérée, art. 796-0 bis).
    graphe, defunt, _ = _graphe_cas_01(date(1956, 3, 10))
    variante, liquidation, fiscalite = _simuler(graphe, defunt, "usufruit_total", referentiel)

    assert variante.libelle == "usufruit_total"
    assert liquidation.masse_partageable == Decimal("500000")
    assert "claire" not in liquidation.parts_brutes
    assert liquidation.parts_brutes == {"alice": Decimal("150000"), "bruno": Decimal("150000")}

    (ligne,) = _lignes_669(liquidation)
    assert ligne.operation == "demembrement"
    assert ligne.montant == Decimal("200000")
    assert ligne.article_version == AS_OF
    assert "70 ans" in ligne.libelle
    assert "2/5" in ligne.libelle  # 4/10 réduit
    assert "3/5" in ligne.detail  # nue-propriété 6/10 réduite

    droits = _droits(fiscalite)
    for ref in ("alice", "bruno"):
        assert droits[ref].part_brute == Decimal("150000")
        assert droits[ref].abattement_residuel == Decimal("100000")
        assert droits[ref].part_taxable == Decimal("50000")
        assert droits[ref].droits_dus == Decimal("8194.35")
    if "claire" in droits:
        assert droits["claire"].droits_dus == Decimal("0")
    assert fiscalite.total == Decimal("16388.70")


@pytest.mark.parametrize(
    ("naissance", "age", "quotite_usufruit"),
    [
        # Bascule 70 -> 71 ans : 71 ans révolus le jour même de l'anniversaire (ADR-014).
        (date(1955, 9, 16), 70, Fraction(4, 10)),  # anniversaire le lendemain du décès
        (date(1955, 9, 15), 71, Fraction(3, 10)),  # anniversaire le jour du décès
        # Bascule 60 -> 61 ans.
        (date(1965, 9, 16), 60, Fraction(5, 10)),
        (date(1965, 9, 15), 61, Fraction(4, 10)),
        # Dernier palier, ouvert : 91 ans révolus et plus.
        (date(1935, 9, 16), 90, Fraction(2, 10)),
        (date(1935, 9, 15), 91, Fraction(1, 10)),
    ],
)
def test_bornes_d_age_du_bareme_669(
    referentiel: ReferentielSnapshot, naissance: date, age: int, quotite_usufruit: Fraction
) -> None:
    """Un conjoint qui atteint l'âge de bascule le jour même du décès passe dans la tranche
    suivante ; la veille de son anniversaire, il reste dans la précédente."""
    # Chaque enfant : 500 000 x 1/2 x (1 - usufruit) = 250 000 x nue-propriété, soit
    #   usufruit 5/10 -> 125 000 ; 4/10 -> 150 000 ; 3/10 -> 175 000 ; 2/10 -> 200 000 ;
    #   1/10 -> 225 000 €.
    attendu_par_enfant = {
        Fraction(5, 10): Decimal("125000"),
        Fraction(4, 10): Decimal("150000"),
        Fraction(3, 10): Decimal("175000"),
        Fraction(2, 10): Decimal("200000"),
        Fraction(1, 10): Decimal("225000"),
    }[quotite_usufruit]
    graphe, defunt, _ = _graphe_cas_01(naissance)
    _, liquidation, _ = _simuler(graphe, defunt, "usufruit_total", referentiel)

    (ligne,) = _lignes_669(liquidation)
    assert f"({age} ans au décès)" in ligne.libelle
    assert ligne.montant == Decimal("500000") * Decimal(quotite_usufruit.numerator) / Decimal(
        quotite_usufruit.denominator
    )
    assert liquidation.parts_brutes["alice"] == attendu_par_enfant
    assert liquidation.parts_brutes["bruno"] == attendu_par_enfant


def test_bascule_a_71_ans_le_jour_du_deces_change_les_droits(
    referentiel: ReferentielSnapshot,
) -> None:
    """La bascule n'est pas cosmétique : à 71 ans révolus le jour du décès, la nue-propriété passe
    à 7/10 et les droits de chaque enfant augmentent."""
    # Alice = Bruno : 500 000 x 1/2 x 7/10 = 175 000 € ; taxable 75 000 € ;
    #   droits 1 380,75 + (75 000 - 15 932) x 20 % = 1 380,75 + 11 813,60 = 13 194,35 € chacun ;
    #   total 26 388,70 € (contre 16 388,70 € la veille de l'anniversaire, voir cas 01).
    graphe, defunt, _ = _graphe_cas_01(date(1955, 9, 15))
    _, _, fiscalite = _simuler(graphe, defunt, "usufruit_total", referentiel)

    droits = _droits(fiscalite)
    for ref in ("alice", "bruno"):
        assert droits[ref].part_taxable == Decimal("75000")
        assert droits[ref].droits_dus == Decimal("13194.35")
    assert fiscalite.total == Decimal("26388.70")


def test_conjoint_sans_date_de_naissance_fait_manquant(referentiel: ReferentielSnapshot) -> None:
    """Sans date de naissance, l'âge du conjoint ne peut être calculé : rien n'est deviné."""
    graphe, defunt, _ = _graphe_cas_01(None)
    devolution = resoudre_devolution(graphe, defunt, AS_OF, "usufruit_total", referentiel)
    (variante,) = devolution.variantes

    with pytest.raises(FaitManquant) as exc_info:
        liquider(graphe, defunt, variante, AS_OF, referentiel)

    assert exc_info.value.code == "date_naissance_conjoint"
    assert exc_info.value.ref == "claire"
    assert exc_info.value.fondement_article == _ARTICLE_669


def test_usufruit_conjoint_sur_bien_deja_demembre_signale(referentiel: ReferentielSnapshot) -> None:
    """Le défunt n'avait que la nue-propriété d'un bien (usufruitier tiers de 85 ans) et le conjoint
    opte pour l'usufruit de la totalité : empiler les deux barèmes de l'art. 669 serait une
    approximation non établie — la configuration est signalée, jamais calculée."""
    graphe, defunt, _ = _graphe_cas_01(date(1956, 3, 10))
    bien_demembre = Bien(
        ref="maison",
        proprietaire=defunt,
        valeur_pleine_propriete=Decimal("500000"),
        demembrement=Demembrement(role_defunt="nu_proprietaire", age_usufruitier=85),
    )
    graphe = replace(graphe, biens=(*graphe.biens, bien_demembre))
    devolution = resoudre_devolution(graphe, defunt, AS_OF, "usufruit_total", referentiel)
    (variante,) = devolution.variantes

    with pytest.raises(ConfigurationNonGeree):
        liquider(graphe, defunt, variante, AS_OF, referentiel)


def test_variante_quart_pp_inchangee(referentiel: ReferentielSnapshot) -> None:
    """En quart en pleine propriété, aucune valorisation art. 669, même si la date de naissance
    du conjoint est connue : le cas 01 reste à l'identique de son attendu."""
    # Claire 1/4 x 500 000 = 125 000 € ; Alice = Bruno 3/8 x 500 000 = 187 500 € ;
    #   taxable 87 500 € -> 1 380,75 + (87 500 - 15 932) x 20 % = 1 380,75 + 14 313,60
    #   = 15 694,35 € chacun ; total 31 388,70 € (eval/cases/01-socle.json).
    for naissance in (date(1956, 3, 10), None):
        graphe, defunt, _ = _graphe_cas_01(naissance)
        _, liquidation, fiscalite = _simuler(graphe, defunt, "quart_pp", referentiel)

        assert _lignes_669(liquidation) == []
        assert liquidation.parts_brutes == {
            "claire": Decimal("125000"),
            "alice": Decimal("187500"),
            "bruno": Decimal("187500"),
        }
        droits = _droits(fiscalite)
        for ref in ("alice", "bruno"):
            assert droits[ref].droits_dus == Decimal("15694.35")
        assert fiscalite.total == Decimal("31388.70")


def test_usufruit_total_avec_representation(referentiel: ReferentielSnapshot) -> None:
    """Paul laisse Claire (née le 10 mars 1956, 70 ans), Alice et Bruno (prédécédé, père de Léa et
    Tom), tous enfants communs. Claire prend l'usufruit total : la nue-propriété de la souche de
    Bruno est valorisée (art. 669) puis répartie entre Léa et Tom, et l'abattement de la souche
    reste divisé entre eux (CGI art. 779, I, al. 2)."""
    # Actif : bien propre de Paul, 800 000 €. Usufruit 4/10 = 320 000 € ; nue-propriété 6/10.
    # Alice : 1/2 x 6/10 x 800 000 = 240 000 € ; abattement entier 100 000 € ; taxable 140 000 €
    #   -> 1 380,75 + (140 000 - 15 932) x 20 % = 1 380,75 + 24 813,60 = 26 194,35 €.
    # Souche Bruno : 1/2 x 6/10 x 800 000 = 240 000 € -> Léa = Tom = 1/4 x 6/10 x 800 000
    #   = 120 000 € ; abattement 100 000 x 1/2 = 50 000 € chacun ; taxable 70 000 €
    #   -> 1 380,75 + (70 000 - 15 932) x 20 % = 1 380,75 + 10 813,60 = 12 194,35 € chacun.
    # Total : 26 194,35 + 2 x 12 194,35 = 50 583,05 €.
    filiations = (
        ("alice", "paul"),
        ("alice", "claire"),
        ("bruno", "paul"),
        ("bruno", "claire"),
        ("lea", "bruno"),
        ("tom", "bruno"),
    )
    graphe = FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "claire": Personne(ref="claire", vivant=True, date_naissance=date(1956, 3, 10)),
            "alice": Personne(ref="alice", vivant=True),
            "bruno": Personne(ref="bruno", vivant=False),
            "lea": Personne(ref="lea", vivant=True),
            "tom": Personne(ref="tom", vivant=True),
        },
        liens_enfant=tuple(LienEnfant(enfant=e, parent=p) for e, p in filiations),
        liens_conjoint=(
            LienConjoint(epoux_a="paul", epoux_b="claire", regime="separation_de_biens"),
        ),
        biens=(Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=Decimal("800000")),),
    )
    variante, liquidation, fiscalite = _simuler(graphe, "paul", "usufruit_total", referentiel)

    heritiers = {h.ref: h for h in variante.heritiers}
    assert heritiers["lea"].represente and heritiers["lea"].souche == "bruno"
    assert heritiers["lea"].quote_part == Fraction(1, 4)
    assert heritiers["lea"].demembrement == "nue_propriete"

    (ligne,) = _lignes_669(liquidation)
    assert ligne.montant == Decimal("320000")
    assert liquidation.parts_brutes == {
        "alice": Decimal("240000"),
        "lea": Decimal("120000"),
        "tom": Decimal("120000"),
    }

    droits = _droits(fiscalite)
    assert droits["alice"].abattement_residuel == Decimal("100000")
    assert droits["alice"].droits_dus == Decimal("26194.35")
    for ref in ("lea", "tom"):
        representant = droits[ref]
        (partage,) = [
            ligne for ligne in representant.lignes if ligne.libelle.startswith("Abattement partagé")
        ]
        assert partage.montant == Decimal("50000")
        assert "1/2" in partage.detail
        assert representant.part_brute == Decimal("120000")
        assert representant.abattement_residuel == Decimal("50000")
        assert representant.part_taxable == Decimal("70000")
        assert representant.droits_dus == Decimal("12194.35")
    assert fiscalite.total == Decimal("50583.05")
