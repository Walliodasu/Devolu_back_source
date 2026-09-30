"""R3 — division de l'abattement de ligne directe entre les représentants d'une même souche.

CGI art. 779, I, al. 2 : « Entre les représentants des enfants prédécédés ou renonçants, cet
abattement se divise d'après les règles de la dévolution légale » (même règle, BOFiP
BOI-ENR-DMTG-10-50-20, § 70). Une souche représentée n'a droit qu'à **un** abattement de
100 000 €, celui de l'enfant représenté, partagé entre ses représentants au prorata de leur part
dans la souche racine — la `quote_part` que R1 calcule déjà par subdivision récursive (C. civ.
art. 753). L'abattement handicap (art. 779, II) est personnel et reste entier. Aucun arrondi
intermédiaire (décision D10) : seuls les droits dus sont arrondis.

Chaque cas est construit en mémoire avec les constructeurs du domaine (comme
`tests/helpers_golden.construire_family_graph`), puis rejoué à travers R1 -> R2 -> R3 comme
`test_tracabilite._toutes_les_lignes`. Les montants attendus sont recalculés à la main en
commentaire, jamais recopiés depuis une sortie du moteur. Barème CGI art. 777, tableau I : 5 %
jusqu'à 8 072 €, 10 % jusqu'à 12 109 €, 15 % jusqu'à 15 932 €, 20 % jusqu'à 552 324 €. Toutes les
parts taxables ci-dessous tombent dans la tranche à 20 %, où les trois premières tranches pèsent
toujours 8 072 x 5 % + 4 037 x 10 % + 3 823 x 15 % = 403,60 + 403,70 + 573,45 = 1 380,75 € ; d'où
droits = 1 380,75 + (taxable - 15 932) x 20 %.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import Bien, FamilyGraph, LienEnfant, Personne
from devolu.domain.resolvers.r1_devolution import HeritierDevolution, resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import DroitsHeritier, calculer_droits
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref

pytestmark = pytest.mark.usefixtures("socket_disabled")

AS_OF = date(2026, 9, 15)
DEFUNT: Ref = "paul"

_THEORIQUE = "Abattement théorique"
_PARTAGE = "Abattement partagé"
_HANDICAP = "Abattement handicap"


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def _simuler(
    referentiel: ReferentielSnapshot,
    *,
    filiations: tuple[tuple[Ref, Ref], ...],
    predecedes: tuple[Ref, ...],
    actif: Decimal,
    handicapes: tuple[Ref, ...] = (),
) -> tuple[dict[Ref, HeritierDevolution], dict[Ref, DroitsHeritier]]:
    """La succession de Paul : `filiations` en paires (enfant, parent), un seul bien propre valant
    `actif`, ni conjoint, ni donation, ni legs — seuls la dévolution et l'abattement jouent donc
    sur les droits. Toute personne absente de `predecedes` est vivante. Retourne les héritiers de
    R1 (pour vérifier les prémisses) et les droits de R3."""
    refs = {DEFUNT} | {ref for filiation in filiations for ref in filiation}
    personnes = {
        ref: Personne(
            ref=ref,
            vivant=ref != DEFUNT and ref not in predecedes,
            handicap=ref in handicapes,
        )
        for ref in refs
    }
    graphe = FamilyGraph(
        personnes=personnes,
        liens_enfant=tuple(
            LienEnfant(enfant=enfant, parent=parent) for enfant, parent in filiations
        ),
        biens=(Bien(ref="bien1", proprietaire=DEFUNT, valeur_pleine_propriete=actif),),
    )
    devolution = resoudre_devolution(graphe, DEFUNT, AS_OF, "sans_objet", referentiel)
    (variante,) = devolution.variantes
    liquidation = liquider(graphe, DEFUNT, variante, AS_OF, referentiel)
    fiscalite = calculer_droits(graphe, DEFUNT, AS_OF, referentiel, variante, liquidation)
    heritiers = {heritier.ref: heritier for heritier in variante.heritiers}
    droits = {resultat.heritier_ref: resultat for resultat in fiscalite.par_heritier}
    return heritiers, droits


def _lignes(droits: DroitsHeritier, debut_libelle: str) -> list[LigneCalcul]:
    return [ligne for ligne in droits.lignes if ligne.libelle.startswith(debut_libelle)]


def test_valeurs_du_referentiel_sous_les_calculs_a_la_main(
    referentiel: ReferentielSnapshot,
) -> None:
    """Les montants attendus ci-dessous sont recalculés à la main à partir de ces valeurs
    (referentiel/*.yaml, millésime 2026-09-15). Si l'une change, c'est ce test qui doit échouer
    le premier — pas un calcul qui deviendrait faux sans dire pourquoi."""
    ligne_directe = referentiel.abattement("enfant", AS_OF)
    assert ligne_directe is not None
    assert ligne_directe.montant == Decimal("100000")
    assert "abattement_handicap" in ligne_directe.cumulable_avec

    handicap = referentiel.abattement("handicap", AS_OF)
    assert handicap is not None
    assert handicap.montant == Decimal("159325")

    tranches = sorted(referentiel.bareme("enfant", AS_OF).tranches, key=lambda t: t.rang)
    assert [(t.borne_sup, t.taux) for t in tranches[:4]] == [
        (Decimal("8072"), Decimal("0.05")),
        (Decimal("12109"), Decimal("0.10")),
        (Decimal("15932"), Decimal("0.15")),
        (Decimal("552324"), Decimal("0.20")),
    ]

    regle = referentiel.regle_arrondi("droits_succession", AS_OF)
    assert (regle.unite, regle.mode) == (Decimal("0.01"), "half_up")


def test_deux_representants_recoivent_chacun_la_moitie_de_l_abattement(
    referentiel: ReferentielSnapshot,
) -> None:
    """Paul laisse Alice, vivante, et Bruno, prédécédé, père de Léa et Tom. La souche de Bruno n'a
    droit qu'à un abattement, divisé par moitié entre ses deux représentants ; la division a sa
    propre `LigneCalcul`, sourcée au même article (779) que l'abattement qu'elle divise."""
    # Actif 800 000 € : Alice 1/2 = 400 000 € ; souche Bruno 400 000 € -> Léa = Tom = 200 000 €
    #   (quote-part 1/4 chacun, soit 1/2 de la souche).
    # Abattement : 100 000 x 1/2 = 50 000 € chacun ; taxable 200 000 - 50 000 = 150 000 €.
    # Droits : 1 380,75 + (150 000 - 15 932) x 20 % = 1 380,75 + 26 813,60 = 28 194,35 €.
    _, droits = _simuler(
        referentiel,
        filiations=(("alice", "paul"), ("bruno", "paul"), ("lea", "bruno"), ("tom", "bruno")),
        predecedes=("bruno",),
        actif=Decimal("800000"),
    )

    for ref in ("lea", "tom"):
        representant = droits[ref]
        assert representant.part_brute == Decimal("200000")
        assert representant.abattement_residuel == Decimal("50000")
        assert representant.part_taxable == Decimal("150000")
        assert representant.droits_dus == Decimal("28194.35")

        (theorique,) = _lignes(representant, _THEORIQUE)
        (partage,) = _lignes(representant, _PARTAGE)
        assert theorique.montant == Decimal("100000")  # celui de Bruno, avant division
        assert partage.montant == Decimal("50000")
        assert partage.operation == "abattement"
        assert partage.article == theorique.article == "CGI-779"
        assert partage.article_version == AS_OF
        assert "1/2" in partage.detail
        assert "bruno" in partage.detail


def test_trois_representants_abattement_au_tiers_exact_seuls_les_droits_arrondis(
    referentiel: ReferentielSnapshot,
) -> None:
    """Trois représentants : 100 000 € / 3 n'a pas d'écriture décimale finie. L'abattement garde
    sa valeur exacte, jamais 33 333,33 €, et seul le montant final des droits est arrondi, selon
    la règle du référentiel (décision D10, referentiel/arrondis.yaml)."""
    # Actif 700 000 € : Alice 350 000 € ; souche Bruno 350 000 € -> Léa = Tom = Zoé
    #   = 700 000 / 6 = 116 666,666... € (quote-part 1/6 chacun, soit 1/3 de la souche).
    # Abattement : 100 000 x 1/3 = 33 333,333... € ; taxable 116 666,666... - 33 333,333...
    #   = 83 333,333... €.
    # Droits : 1 380,75 + (83 333,333... - 15 932) x 20 % = 1 380,75 + 13 480,2666...
    #   = 14 861,01666... € -> 14 861,02 € au centime le plus proche (half_up). Une troncature
    #   donnerait 14 861,01 € ; arrondir chaque tranche (13 480,27 €) ferait tomber la somme des
    #   lignes pile sur 14 861,02 € : les assertions ci-dessous écartent ces deux lectures.
    _, droits = _simuler(
        referentiel,
        filiations=(
            ("alice", "paul"),
            ("bruno", "paul"),
            ("lea", "bruno"),
            ("tom", "bruno"),
            ("zoe", "bruno"),
        ),
        predecedes=("bruno",),
        actif=Decimal("700000"),
    )
    tiers = Decimal(100000) / 3
    regle = referentiel.regle_arrondi("droits_succession", AS_OF)

    for ref in ("lea", "tom", "zoe"):
        representant = droits[ref]
        (partage,) = _lignes(representant, _PARTAGE)
        assert partage.montant == tiers
        assert "1/3" in partage.detail
        assert representant.abattement_residuel == tiers
        assert representant.abattement_residuel != Decimal("33333.33")
        assert representant.part_brute == Decimal(700000) / 6
        assert representant.part_taxable == representant.part_brute - tiers

        assert representant.droits_dus == Decimal("14861.02")
        assert representant.droits_dus == representant.droits_dus.quantize(regle.unite)
        # Les tranches gardent leur valeur exacte (14 861,01666... €) : l'arrondi ne porte que
        # sur leur somme, et au plus proche.
        somme_tranches = sum(
            (ligne.montant for ligne in representant.lignes if ligne.operation == "tranche"),
            start=Decimal("0"),
        )
        assert somme_tranches != representant.droits_dus
        assert abs(somme_tranches - representant.droits_dus) < regle.unite / 2


def test_representation_a_deux_niveaux_partage_l_abattement_de_la_souche_racine(
    referentiel: ReferentielSnapshot,
) -> None:
    """Bruno, prédécédé, avait un fils unique, Tom, lui-même prédécédé et père de Nina et Léo.
    Nina et Léo se partagent l'abattement de Bruno, l'enfant représenté racine : la traversée de
    Tom n'ouvre aucun abattement supplémentaire."""
    # Actif 1 000 000 € : Alice 500 000 € ; souche Bruno 500 000 € -> (via Tom) Nina = Léo
    #   = 250 000 € (quote-part 1/4 chacun, soit 1/2 de la souche).
    # Abattement : 100 000 x 1/2 = 50 000 € chacun ; taxable 250 000 - 50 000 = 200 000 €.
    # Droits : 1 380,75 + (200 000 - 15 932) x 20 % = 1 380,75 + 36 813,60 = 38 194,35 €.
    heritiers, droits = _simuler(
        referentiel,
        filiations=(
            ("alice", "paul"),
            ("bruno", "paul"),
            ("tom", "bruno"),
            ("nina", "tom"),
            ("leo", "tom"),
        ),
        predecedes=("bruno", "tom"),
        actif=Decimal("1000000"),
    )

    assert "tom" not in droits
    for ref in ("nina", "leo"):
        assert heritiers[ref].degre == 3
        representant = droits[ref]
        (partage,) = _lignes(representant, _PARTAGE)
        assert partage.montant == Decimal("50000")
        assert "bruno" in partage.detail  # la souche racine, pas Tom
        assert representant.abattement_residuel == Decimal("50000")
        assert representant.part_taxable == Decimal("200000")
        assert representant.droits_dus == Decimal("38194.35")


def test_souche_a_bifurcation_divise_l_abattement_selon_la_devolution_legale(
    referentiel: ReferentielSnapshot,
) -> None:
    """Bruno, prédécédé, laisse Léa (vivante) et Tom (prédécédé, père de Nina et Léo). L'abattement
    de Bruno se divise « d'après les règles de la dévolution légale », donc selon la subdivision
    de la souche (C. civ. art. 753) — ni à parts égales entre les trois représentants
    (33 333,33 € chacun), ni un abattement par sous-souche (100 000 € à Léa, 50 000 € à Nina et à
    Léo)."""
    # Actif 800 000 € : Alice 400 000 € ; souche Bruno 400 000 € -> Léa 1/2 = 200 000 € ; Tom 1/2,
    #   subdivisé -> Nina = Léo = 100 000 € (quotes-parts 1/4, 1/8, 1/8 de la succession).
    # Abattement : Léa 100 000 x 1/2 = 50 000 € ; Nina = Léo = 100 000 x 1/4 = 25 000 €.
    # Léa : taxable 150 000 € -> 1 380,75 + 134 068 x 20 % = 1 380,75 + 26 813,60 = 28 194,35 €.
    # Nina / Léo : taxable 100 000 - 25 000 = 75 000 € -> 1 380,75 + 59 068 x 20 %
    #   = 1 380,75 + 11 813,60 = 13 194,35 €.
    heritiers, droits = _simuler(
        referentiel,
        filiations=(
            ("alice", "paul"),
            ("bruno", "paul"),
            ("lea", "bruno"),
            ("tom", "bruno"),
            ("nina", "tom"),
            ("leo", "tom"),
        ),
        predecedes=("bruno", "tom"),
        actif=Decimal("800000"),
    )

    attendus = {
        # ref : (quote-part R1, part brute, abattement, fraction de la souche, droits dus)
        "lea": (Fraction(1, 4), "200000", "50000", "1/2", "28194.35"),
        "nina": (Fraction(1, 8), "100000", "25000", "1/4", "13194.35"),
        "leo": (Fraction(1, 8), "100000", "25000", "1/4", "13194.35"),
    }
    for ref, (quote_part, part_brute, abattement, fraction, droits_dus) in attendus.items():
        assert heritiers[ref].quote_part == quote_part
        representant = droits[ref]
        (partage,) = _lignes(representant, _PARTAGE)
        assert representant.part_brute == Decimal(part_brute)
        assert partage.montant == Decimal(abattement)
        assert fraction in partage.detail
        assert representant.abattement_residuel == Decimal(abattement)
        assert representant.droits_dus == Decimal(droits_dus)

    # Une souche, un abattement : ses parts reconstituent exactement les 100 000 € de Bruno.
    parts_d_abattement = [_lignes(droits[ref], _PARTAGE)[0].montant for ref in attendus]
    assert sum(parts_d_abattement, start=Decimal("0")) == Decimal("100000")


def test_representant_handicape_abattement_ligne_directe_divise_handicap_entier(
    referentiel: ReferentielSnapshot,
) -> None:
    """Léa, représentante de Bruno, est handicapée : l'abattement de ligne directe se divise avec
    son frère (art. 779, I, al. 2), mais l'abattement handicap (art. 779, II) est personnel — elle
    le reçoit entier, en plus de sa part d'abattement de ligne directe."""
    # Actif 1 000 000 € : Alice 500 000 € ; souche Bruno 500 000 € -> Léa = Tom = 250 000 €.
    # Léa : 100 000 x 1/2 = 50 000 € + abattement handicap entier 159 325 €
    #   (referentiel/abattements.yaml, abattement_handicap) = 209 325 € ;
    #   taxable 250 000 - 209 325 = 40 675 € -> 1 380,75 + (40 675 - 15 932) x 20 %
    #   = 1 380,75 + 4 948,60 = 6 329,35 €.
    #   Témoins : handicap divisé lui aussi -> 50 000 + 79 662,50 = 129 662,50 € d'abattement,
    #   22 261,85 € de droits ; rien de divisé -> 259 325 € > 250 000 €, 0 € de droits.
    # Tom : 50 000 € ; taxable 200 000 € -> 1 380,75 + 184 068 x 20 % = 38 194,35 €.
    _, droits = _simuler(
        referentiel,
        filiations=(("alice", "paul"), ("bruno", "paul"), ("lea", "bruno"), ("tom", "bruno")),
        predecedes=("bruno",),
        actif=Decimal("1000000"),
        handicapes=("lea",),
    )

    lea = droits["lea"]
    (partage,) = _lignes(lea, _PARTAGE)
    (handicap,) = _lignes(lea, _HANDICAP)
    assert partage.montant == Decimal("50000")
    assert handicap.montant == Decimal("159325")
    assert lea.abattement_residuel == Decimal("209325")
    assert lea.part_taxable == Decimal("40675")
    assert lea.droits_dus == Decimal("6329.35")

    tom = droits["tom"]
    (partage_tom,) = _lignes(tom, _PARTAGE)
    assert partage_tom.montant == Decimal("50000")
    assert _lignes(tom, _HANDICAP) == []
    assert tom.abattement_residuel == Decimal("50000")
    assert tom.droits_dus == Decimal("38194.35")


def test_enfant_vivant_a_cote_d_une_souche_representee_garde_l_abattement_entier(
    referentiel: ReferentielSnapshot,
) -> None:
    """Alice, vivante, hérite de son chef (C. civ. art. 734) : la division de l'art. 779, I, al. 2
    ne vise que les représentants, jamais l'enfant vivant qui concourt avec eux — même quand il a
    lui-même une descendante (Zoé, qui n'hérite pas)."""
    # Actif 600 000 € : Alice 300 000 € ; souche Bruno 300 000 € -> Léa = Tom = 150 000 €.
    # Alice : abattement entier 100 000 € ; taxable 200 000 € -> 1 380,75 + 184 068 x 20 %
    #   = 1 380,75 + 36 813,60 = 38 194,35 €.
    # Léa / Tom (témoins : la représentation joue bien dans ce cas) : 50 000 € ; taxable
    #   100 000 € -> 1 380,75 + 84 068 x 20 % = 1 380,75 + 16 813,60 = 18 194,35 €.
    heritiers, droits = _simuler(
        referentiel,
        filiations=(
            ("alice", "paul"),
            ("zoe", "alice"),
            ("bruno", "paul"),
            ("lea", "bruno"),
            ("tom", "bruno"),
        ),
        predecedes=("bruno",),
        actif=Decimal("600000"),
    )

    assert heritiers["alice"].represente is False
    assert "zoe" not in droits
    alice = droits["alice"]
    (theorique,) = _lignes(alice, _THEORIQUE)
    assert theorique.montant == Decimal("100000")
    assert _lignes(alice, _PARTAGE) == []
    assert alice.abattement_residuel == Decimal("100000")
    assert alice.part_taxable == Decimal("200000")
    assert alice.droits_dus == Decimal("38194.35")

    for ref in ("lea", "tom"):
        (partage,) = _lignes(droits[ref], _PARTAGE)
        assert partage.montant == Decimal("50000")
        assert droits[ref].droits_dus == Decimal("18194.35")


def test_souche_a_un_seul_representant_garde_l_abattement_entier(
    referentiel: ReferentielSnapshot,
) -> None:
    """Léa représente seule Bruno : elle recueille toute la souche, donc tout son abattement. Sa
    quote-part dans la succession (1/2) n'est pas sa part dans la souche (1/1) — confondre les deux
    lui retirerait 50 000 € d'abattement à tort."""
    # Actif 800 000 € : Alice 400 000 € ; souche Bruno 400 000 € -> Léa seule, 400 000 €.
    # Abattement : 100 000 x (1/2 / 1/2) = 100 000 € entier, rien à partager.
    # Droits : 1 380,75 + (300 000 - 15 932) x 20 % = 1 380,75 + 56 813,60 = 58 194,35 €.
    heritiers, droits = _simuler(
        referentiel,
        filiations=(("alice", "paul"), ("bruno", "paul"), ("lea", "bruno")),
        predecedes=("bruno",),
        actif=Decimal("800000"),
    )

    assert heritiers["lea"].represente is True
    assert heritiers["lea"].quote_part == Fraction(1, 2)
    lea = droits["lea"]
    (theorique,) = _lignes(lea, _THEORIQUE)
    assert theorique.montant == Decimal("100000")
    assert _lignes(lea, _PARTAGE) == []
    assert lea.abattement_residuel == Decimal("100000")
    assert lea.part_taxable == Decimal("300000")
    assert lea.droits_dus == Decimal("58194.35")
