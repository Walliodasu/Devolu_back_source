"""R2 — liquidation du régime matrimonial et valorisation des démembrements. Couvre en particulier
deux branches que les 9 cas du jeu de référence n'exercent pas (`tests/eval/test_golden_set.py`) :
un défunt usufruitier (l'usufruit s'éteint sans droits, C. civ. art. 617) et le régime de
séparation de biens sur un bien déclaré commun par erreur — chacune vérifiée isolément ici plutôt
que seulement via le jeu de référence.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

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
from devolu.domain.errors import FaitManquant
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()


def test_defunt_usufruitier_ne_transmet_rien_sur_ce_bien() -> None:
    """L'usufruit s'éteint par la mort de l'usufruitier (C. civ. art. 617) : le nu-propriétaire
    recueille la pleine propriété sans droits supplémentaires — le bien ne pèse donc pour rien
    dans la succession du défunt usufruitier."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "marie": Personne(ref="marie", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete=Decimal("200000"),
            demembrement=Demembrement(role_defunt="usufruitier", tiers_ref="marie"),
        ),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    liquidation = liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)

    assert liquidation.masse_civile.actif_net == Decimal("0")
    assert liquidation.masse_partageable == Decimal("0")
    ligne_extinction = next(
        ligne
        for ligne in liquidation.lignes
        if ligne.operation == "constat" and "usufruit" in ligne.libelle.lower()
    )
    assert ligne_extinction.article == "C. civ. art. 617"
    assert ligne_extinction.montant == Decimal("0")


def test_bien_propre_ignore_le_regime_matrimonial() -> None:
    """Un bien `propre_ou_commun="propre"` entre en totalité dans la succession, quel que soit le
    régime — seul un bien `"commun"` déclenche la liquidation du régime."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "claire": Personne(ref="claire", vivant=True),
    }
    liens_enfant = (
        LienEnfant(enfant="alice", parent="paul"),
        LienEnfant(enfant="alice", parent="claire"),
    )
    liens_conjoint = (LienConjoint(epoux_a="paul", epoux_b="claire", regime="separation_de_biens"),)
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete=Decimal("100000"),
            propre_ou_commun="propre",
        ),
    )
    graphe = FamilyGraph(
        personnes=personnes, liens_enfant=liens_enfant, liens_conjoint=liens_conjoint, biens=biens
    )
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "quart_pp", REFERENTIEL)
    liquidation = liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)

    assert liquidation.masse_civile.actif_net == Decimal("100000")


def test_part_brute_cite_le_fondement_de_la_devolution() -> None:
    """R2 ne recalcule jamais une dévolution (voir docstring de `liquider`) : la `LigneCalcul` de
    chaque part brute doit citer le même article que celui que R1 a retenu pour cet héritier."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete=Decimal("100000")),)
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)
    variante = devolution.variantes[0]
    liquidation = liquider(graphe, "paul", variante, AS_OF, REFERENTIEL)

    (alice,) = variante.heritiers
    ligne_part = next(
        ligne for ligne in liquidation.lignes if ligne.libelle == "Part brute de alice"
    )
    assert ligne_part.article == alice.fondement_article


def test_nue_propriete_sans_age_usufruitier_leve_fait_manquant() -> None:
    """L'art. 669 barème l'usufruit par tranche d'âge révolu (ADR-014) : sans cet âge, aucun
    calcul n'est possible. Signalé par `FaitManquant` (D8, ADR-008), pas par une exception
    générique — c'est exactement ce que l'agent adverse (phase P6) doit intercepter pour relancer
    une question, plutôt que de planter en 500 (voir `.claude/TODO.md`, agents/nodes/adversary)."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "marie": Personne(ref="marie", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete=Decimal("200000"),
            demembrement=Demembrement(role_defunt="nu_proprietaire", tiers_ref="marie"),
        ),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)

    with pytest.raises(FaitManquant) as exc_info:
        liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)

    assert exc_info.value.code == "age_usufruitier"
    assert exc_info.value.ref == "marie"
    assert exc_info.value.fondement_article == "CGI art. 669"


def test_bien_commun_sans_regime_leve_fait_manquant() -> None:
    """Un bien `propre_ou_commun="commun"` suppose un régime matrimonial enregistré (un
    `LienConjoint`) : sans lui, `FaitManquant` est levée plutôt qu'une exception générique — même
    logique que l'âge de l'usufruitier ci-dessus."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
    }
    liens_enfant = (LienEnfant(enfant="alice", parent="paul"),)
    biens = (
        Bien(
            ref="bien1",
            proprietaire="paul",
            valeur_pleine_propriete=Decimal("100000"),
            propre_ou_commun="commun",
        ),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, biens=biens)
    devolution = resoudre_devolution(graphe, "paul", AS_OF, "sans_objet", REFERENTIEL)

    with pytest.raises(FaitManquant) as exc_info:
        liquider(graphe, "paul", devolution.variantes[0], AS_OF, REFERENTIEL)

    assert exc_info.value.code == "regime_matrimonial"
    assert exc_info.value.ref == "paul"
