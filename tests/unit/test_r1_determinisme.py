"""R1 — déterminisme (NFR CDC §1.8) : deux exécutions sur la même entrée produisent des objets
égaux, y compris l'ordre des listes."""

from __future__ import annotations

from datetime import date

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import FamilyGraph, LienEnfant, Personne
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from tests.helpers_golden import charger_cas, construire_family_graph

AS_OF = date(2026, 9, 15)


def _referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def test_deux_executions_identiques_sur_le_cas_03() -> None:
    """Les personnes du cas 03 ne sont volontairement pas déjà triées par référence dans le YAML
    (`alice`, `chloe`, `bruno`, `lea`, `tom`) : si le tri stable n'était pas réellement appliqué
    par `souches()`/`representants()`, ce test le révélerait."""
    cas = charger_cas("03-representation-une-souche")
    g = construire_family_graph(cas.entree)
    referentiel = _referentiel()

    resultat_1 = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)
    resultat_2 = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)

    assert resultat_1 == resultat_2
    refs_1 = [h.ref for h in resultat_1.variantes[0].heritiers]
    refs_2 = [h.ref for h in resultat_2.variantes[0].heritiers]
    assert refs_1 == refs_2

    # L'ordre garanti n'est pas un tri alphabétique global des héritiers (une souche
    # représentée par plusieurs personnes reste groupée à la place de son auteur dans l'ordre
    # des souches) : c'est un tri par souche (auteur trié), puis par représentant au sein de
    # chaque souche — exactement ce que produit "alice" < "bruno" < "chloe" comme ordre des
    # souches, avec "lea" < "tom" au sein de la souche "bruno".
    assert refs_1 == ["alice", "lea", "tom", "chloe"]


def test_deux_referentiels_distincts_donnent_le_meme_resultat() -> None:
    """Le déterminisme ne doit pas dépendre d'un état partagé entre deux appels : deux instances
    de `ReferentielSnapshot` construites séparément donnent le même résultat."""
    cas = charger_cas("04-representation-deux-niveaux")
    g = construire_family_graph(cas.entree)

    resultat_1 = resoudre_devolution(g, "paul", AS_OF, "sans_objet", ReferentielSnapshot())
    resultat_2 = resoudre_devolution(g, "paul", AS_OF, "sans_objet", ReferentielSnapshot())

    assert resultat_1 == resultat_2


def test_ordre_de_construction_du_graphe_ne_change_pas_le_resultat() -> None:
    """Deux `FamilyGraph` portant les mêmes personnes et les mêmes liens, mais construits avec
    les tuples de liens dans un ordre différent, doivent produire une dévolution identique — la
    sortie ne doit jamais dépendre de l'ordre d'écriture du cas source."""

    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "alice": Personne(ref="alice", vivant=True),
        "bruno": Personne(ref="bruno", vivant=False),
        "lea": Personne(ref="lea", vivant=True),
        "tom": Personne(ref="tom", vivant=True),
    }
    liens_ordre_a = (
        LienEnfant(enfant="alice", parent="paul"),
        LienEnfant(enfant="bruno", parent="paul"),
        LienEnfant(enfant="lea", parent="bruno"),
        LienEnfant(enfant="tom", parent="bruno"),
    )
    liens_ordre_b = tuple(reversed(liens_ordre_a))

    referentiel = _referentiel()
    g_a = FamilyGraph(personnes=personnes, liens_enfant=liens_ordre_a)
    g_b = FamilyGraph(personnes=personnes, liens_enfant=liens_ordre_b)

    resultat_a = resoudre_devolution(g_a, "paul", AS_OF, "sans_objet", referentiel)
    resultat_b = resoudre_devolution(g_b, "paul", AS_OF, "sans_objet", referentiel)

    assert resultat_a == resultat_b
