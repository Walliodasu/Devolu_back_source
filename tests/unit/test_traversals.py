"""Traversées du graphe familial (`domain.case.traversals`) — le cœur de la décision D1.

Deux familles de tests : des exemples déterministes repris directement des cas 01, 03 et 04 du
jeu de référence (P1), pour que P1 et P2 se vérifient mutuellement ; et une propriété générale
vérifiée par `hypothesis` sur des arbres familiaux générés aléatoirement.
"""

from __future__ import annotations

from fractions import Fraction

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from devolu.domain.case.models import FamilyGraph, LienEnfant, Personne
from devolu.domain.case.traversals import (
    Representant,
    degre_parente,
    ordre_appele,
    representants,
    souches,
)
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.values import Ref

# ---------------------------------------------------------------------------
# Exemples déterministes, repris des cas 03 et 04 du jeu de référence (eval/cases/).
# ---------------------------------------------------------------------------


def _graphe_cas_03() -> FamilyGraph:
    """Paul, veuf : Alice et Chloé vivantes, Bruno prédécédé laissant Léa et Tom."""
    return FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "alice": Personne(ref="alice", vivant=True),
            "chloe": Personne(ref="chloe", vivant=True),
            "bruno": Personne(ref="bruno", vivant=False),
            "lea": Personne(ref="lea", vivant=True),
            "tom": Personne(ref="tom", vivant=True),
        },
        liens_enfant=(
            LienEnfant(enfant="alice", parent="paul"),
            LienEnfant(enfant="chloe", parent="paul"),
            LienEnfant(enfant="bruno", parent="paul"),
            LienEnfant(enfant="lea", parent="bruno"),
            LienEnfant(enfant="tom", parent="bruno"),
        ),
    )


def _graphe_cas_04() -> FamilyGraph:
    """Paul, veuf : Alice vivante ; Bruno prédécédé, son fils Tom aussi prédécédé, laissant
    Nina et Léo (représentation à deux niveaux)."""
    return FamilyGraph(
        personnes={
            "paul": Personne(ref="paul", vivant=False),
            "alice": Personne(ref="alice", vivant=True),
            "bruno": Personne(ref="bruno", vivant=False),
            "tom": Personne(ref="tom", vivant=False),
            "nina": Personne(ref="nina", vivant=True),
            "leo": Personne(ref="leo", vivant=True),
        },
        liens_enfant=(
            LienEnfant(enfant="alice", parent="paul"),
            LienEnfant(enfant="bruno", parent="paul"),
            LienEnfant(enfant="tom", parent="bruno"),
            LienEnfant(enfant="nina", parent="tom"),
            LienEnfant(enfant="leo", parent="tom"),
        ),
    )


def test_cas_03_une_souche_representee() -> None:
    g = _graphe_cas_03()
    les_souches = souches(g, "paul")
    assert [s.auteur for s in les_souches] == ["alice", "bruno", "chloe"]  # trié par ref

    assert [r.ref for r in representants(g, "alice")] == ["alice"]
    assert [r.ref for r in representants(g, "chloe")] == ["chloe"]

    reps_bruno = representants(g, "bruno")
    assert {r.ref for r in reps_bruno} == {"lea", "tom"}
    assert all(r.degre == 2 for r in reps_bruno)
    assert all(r.souche == "bruno" for r in reps_bruno)


def test_cas_04_representation_a_deux_niveaux() -> None:
    g = _graphe_cas_04()
    reps_bruno = representants(g, "bruno")
    assert {r.ref for r in reps_bruno} == {"nina", "leo"}
    assert all(r.degre == 3 for r in reps_bruno), (
        "Nina et Léo sont au 3e degré (arrière-petits-enfants)"
    )

    reps_alice = representants(g, "alice")
    assert reps_alice == [
        Representant(ref="alice", souche="alice", degre=1, part_relative=Fraction(1))
    ]


def test_ordre_appele_descendants() -> None:
    assert ordre_appele(_graphe_cas_03(), "paul") == "descendants"


def test_family_graph_accesseurs() -> None:
    g = _graphe_cas_03()
    assert g.personne("alice").vivant is True
    assert g.vivant("bruno") is False


def test_ordre_appele_hors_perimetre_leve_configuration_non_geree() -> None:
    g = FamilyGraph(personnes={"seul": Personne(ref="seul", vivant=False)})
    with pytest.raises(ConfigurationNonGeree):
        ordre_appele(g, "seul")


def test_degre_parente_ligne_directe_et_collaterale() -> None:
    g = _graphe_cas_03()
    assert degre_parente(g, "paul", "alice") == 1
    assert degre_parente(g, "paul", "lea") == 2  # petite-fille
    assert degre_parente(g, "alice", "chloe") == 2  # sœurs, via Paul
    assert degre_parente(g, "lea", "tom") == 2  # frère et sœur, via Bruno
    assert degre_parente(g, "alice", "lea") == 3  # tante / nièce


def test_degre_parente_reflexif_vaut_zero() -> None:
    g = _graphe_cas_03()
    assert degre_parente(g, "alice", "alice") == 0


def test_degre_parente_aucun_lien() -> None:
    g = FamilyGraph(
        personnes={"a": Personne(ref="a", vivant=True), "b": Personne(ref="b", vivant=True)}
    )
    assert degre_parente(g, "a", "b") is None


def test_reference_inconnue_leve_key_error_plutot_que_de_se_taire() -> None:
    """Régression trouvée par la vérification indépendante de la phase P2 : sans ce garde-fou,
    `souches`/`ordre_appele` sur une référence inexistante (typiquement une faute de frappe côté
    appelant) produisaient le même résultat qu'une souche légitimement éteinte — un `defunt`
    inconnu ne doit jamais se confondre avec « aucun descendant »."""
    g = _graphe_cas_03()

    with pytest.raises(KeyError):
        souches(g, "personne-qui-nexiste-pas")
    with pytest.raises(KeyError):
        representants(g, "personne-qui-nexiste-pas")
    with pytest.raises(KeyError):
        degre_parente(g, "personne-qui-nexiste-pas", "alice")
    with pytest.raises(KeyError):
        ordre_appele(g, "personne-qui-nexiste-pas")


def test_representants_profondeur_excessive_signalee_pas_approximee() -> None:
    """Une chaîne de prédécès de 8 générations dépasse `max_degre=6` par défaut : la NFR
    « aveu d'ignorance » impose de signaler, jamais de deviner un résultat partiel."""
    refs = [f"p{i}" for i in range(9)]
    personnes = {ref: Personne(ref=ref, vivant=(ref == refs[-1])) for ref in refs}
    liens = tuple(LienEnfant(enfant=refs[i + 1], parent=refs[i]) for i in range(len(refs) - 1))
    g = FamilyGraph(personnes=personnes, liens_enfant=liens)

    with pytest.raises(ConfigurationNonGeree):
        representants(g, refs[0])


# ---------------------------------------------------------------------------
# Propriété générale, vérifiée par hypothesis sur des arbres familiaux aléatoires.
# ---------------------------------------------------------------------------

_REFS = tuple(f"p{i}" for i in range(8))


@st.composite
def _arbre_genealogique(draw: st.DrawFn) -> FamilyGraph:
    """Une forêt valide : chaque personne (sauf la première) a 0 ou 1 parent, choisi parmi les
    personnes d'indice strictement inférieur — ce qui exclut tout cycle par construction. Statut
    vivant/mort tiré indépendamment pour chacune."""
    n = len(_REFS)
    vivants = draw(st.lists(st.booleans(), min_size=n, max_size=n))
    liens: list[LienEnfant] = []
    for i in range(1, n):
        if draw(st.booleans()):
            parent_idx = draw(st.integers(min_value=0, max_value=i - 1))
            liens.append(LienEnfant(enfant=_REFS[i], parent=_REFS[parent_idx]))
    personnes = {_REFS[i]: Personne(ref=_REFS[i], vivant=vivants[i]) for i in range(n)}
    return FamilyGraph(personnes=personnes, liens_enfant=tuple(liens))


def _chemins_depuis(g: FamilyGraph, origine: Ref) -> dict[Ref, list[Ref]]:
    """Pour chaque descendant de `origine` (origine incluse), le chemin complet depuis `origine`
    jusqu'à lui, bornes incluses. Indépendant de l'algorithme de `representants` : sert de
    caractérisation de référence pour la propriété testée ci-dessous."""
    chemins: dict[Ref, list[Ref]] = {origine: [origine]}
    a_traiter = [origine]
    while a_traiter:
        courant = a_traiter.pop()
        for enfant in g.enfants_de.get(courant, ()):
            chemins[enfant] = [*chemins[courant], enfant]
            a_traiter.append(enfant)
    return chemins


@given(g=_arbre_genealogique(), indice_souche=st.integers(min_value=0, max_value=len(_REFS) - 1))
@settings(max_examples=300)
def test_invariant_representants(g: FamilyGraph, indice_souche: int) -> None:
    souche = _REFS[indice_souche]

    try:
        reps = representants(g, souche, max_degre=len(_REFS))
    except ConfigurationNonGeree:
        # Peut se produire pour deux raisons : la profondeur maximale dépassée (ne devrait pas
        # arriver avec max_degre = len(_REFS) sur une forêt de len(_REFS) personnes), ou une
        # branche interne totalement éteinte sans descendance alors que la souche a des
        # représentants ailleurs (droit d'accroissement intra-souche, hors périmètre — voir
        # `case.traversals.representants`). Dans les deux cas, ce n'est pas ce que ce test vérifie.
        return

    # Caractérisation indépendante de l'ensemble attendu : un descendant `d` (origine incluse)
    # est un représentant valide ssi il est vivant ET que tous les nœuds du chemin depuis la
    # souche jusqu'à lui, `d` exclu, sont morts (ADR : équivalent du ALL(...) du CDC §2.4).
    chemins = _chemins_depuis(g, souche)
    attendu = {
        ref
        for ref, chemin in chemins.items()
        if g.vivant(ref) and all(not g.vivant(n) for n in chemin[:-1])
    }

    obtenu = {r.ref for r in reps}
    assert obtenu == attendu

    # Jamais de doublon.
    assert len(reps) == len(obtenu)

    # Jamais un représentant dont un ascendant strictement intermédiaire (entre la souche et lui)
    # est vivant.
    for r in reps:
        chemin = chemins[r.ref]
        assert all(not g.vivant(n) for n in chemin[:-1])

    # Les `part_relative` de tous les représentants d'une même souche somment exactement à 1 —
    # invariant central de la correction trouvée par la vérification indépendante de la phase P4
    # (ROUGE : un partage à plat entre toutes les feuilles, au lieu d'une subdivision récursive
    # par branche, art. 753 C. civ.).
    if reps:
        assert sum((r.part_relative for r in reps), start=Fraction(0)) == Fraction(1)


def test_bifurcation_interne_repartit_par_subdivision_recursive_pas_a_plat() -> None:
    """Régression exacte du défaut trouvé par la vérification indépendante de la phase P4 :
    Bruno (prédécédé) a deux enfants, Béatrice (vivante) et Charles (prédécédé) ; Charles a
    trois enfants vivants X, Y, Z. Un partage à plat entre les 4 feuilles donnerait 1/4 à chacun ;
    la subdivision récursive (art. 753 : « par subdivision de souche ») donne à Béatrice la
    moitié de la souche (elle représente seule sa branche) et à X, Y, Z un sixième chacun (ils se
    partagent l'autre moitié, celle de la branche de Charles)."""
    g = FamilyGraph(
        personnes={
            "bruno": Personne(ref="bruno", vivant=False),
            "beatrice": Personne(ref="beatrice", vivant=True),
            "charles": Personne(ref="charles", vivant=False),
            "x": Personne(ref="x", vivant=True),
            "y": Personne(ref="y", vivant=True),
            "z": Personne(ref="z", vivant=True),
        },
        liens_enfant=(
            LienEnfant(enfant="beatrice", parent="bruno"),
            LienEnfant(enfant="charles", parent="bruno"),
            LienEnfant(enfant="x", parent="charles"),
            LienEnfant(enfant="y", parent="charles"),
            LienEnfant(enfant="z", parent="charles"),
        ),
    )

    reps = representants(g, "bruno")
    parts = {r.ref: r.part_relative for r in reps}

    assert parts == {
        "beatrice": Fraction(1, 2),
        "x": Fraction(1, 6),
        "y": Fraction(1, 6),
        "z": Fraction(1, 6),
    }
    assert sum(parts.values(), start=Fraction(0)) == Fraction(1)


def test_branche_interne_eteinte_sans_descendance_leve_configuration_non_geree() -> None:
    """Une branche interne (pas la souche elle-même) totalement éteinte, alors que la souche a
    des représentants ailleurs : le droit d'accroissement entre co-représentants d'une même
    souche est hors périmètre — signalé plutôt qu'une part silencieusement perdue."""
    g = FamilyGraph(
        personnes={
            "bruno": Personne(ref="bruno", vivant=False),
            "beatrice": Personne(ref="beatrice", vivant=True),
            "charles": Personne(ref="charles", vivant=False),  # aucun enfant
        },
        liens_enfant=(
            LienEnfant(enfant="beatrice", parent="bruno"),
            LienEnfant(enfant="charles", parent="bruno"),
        ),
    )

    with pytest.raises(ConfigurationNonGeree):
        representants(g, "bruno")


def test_souche_entiere_eteinte_sans_descendance_retourne_liste_vide() -> None:
    """À la différence d'une branche interne, la souche elle-même (degré 1) totalement éteinte
    sans descendance est un cas légitime (droit d'accroissement entre souches, déjà géré par
    l'exclusion des souches vides — voir `resolvers.r1_devolution._souches_peuplees`) : liste
    vide, jamais une exception."""
    g = FamilyGraph(
        personnes={"bruno": Personne(ref="bruno", vivant=False)},
    )
    assert representants(g, "bruno") == []


def test_lignee_a_enfant_unique_qui_seteint_sans_bifurcation_retourne_liste_vide() -> None:
    """Régression exacte trouvée par la RE-vérification indépendante de la phase P4 : une lignée
    à enfant unique qui s'éteint au 2ᵉ degré, SANS AUCUNE bifurcation — Bruno (prédécédé) n'a
    qu'un seul enfant, Marc (prédécédé), lui-même sans descendance — doit donner une souche vide,
    exactement comme si elle s'était éteinte dès le 1ᵉʳ degré. La première version du correctif
    (critère local `degre == 1`) levait ici `ConfigurationNonGeree` à tort : aucun autre
    représentant n'existe dans cette souche à qui accroître, ce n'est pas un cas de bifurcation."""
    g = FamilyGraph(
        personnes={
            "bruno": Personne(ref="bruno", vivant=False),
            "marc": Personne(ref="marc", vivant=False),
        },
        liens_enfant=(LienEnfant(enfant="marc", parent="bruno"),),
    )
    assert representants(g, "bruno") == []


def test_branche_eteinte_a_cote_dun_frere_vivant_leve_mais_lignee_seule_ne_leve_pas() -> None:
    """Distingue les deux situations que la re-vérification a demandé de ne pas confondre : une
    branche interne éteinte *à côté d'un frère vivant dans la même souche* doit lever (le cas visé
    par le premier correctif) ; la même extinction, *seule dans sa lignée*, ne doit pas lever (le
    cas de régression corrigé ensuite)."""
    g_avec_frere_vivant = FamilyGraph(
        personnes={
            "bruno": Personne(ref="bruno", vivant=False),
            "beatrice": Personne(ref="beatrice", vivant=True),
            "marc": Personne(ref="marc", vivant=False),
        },
        liens_enfant=(
            LienEnfant(enfant="beatrice", parent="bruno"),
            LienEnfant(enfant="marc", parent="bruno"),
        ),
    )
    with pytest.raises(ConfigurationNonGeree):
        representants(g_avec_frere_vivant, "bruno")

    g_lignee_seule = FamilyGraph(
        personnes={
            "bruno": Personne(ref="bruno", vivant=False),
            "marc": Personne(ref="marc", vivant=False),
        },
        liens_enfant=(LienEnfant(enfant="marc", parent="bruno"),),
    )
    assert representants(g_lignee_seule, "bruno") == []


@given(g=_arbre_genealogique())
@settings(max_examples=300)
def test_invariant_souches_couvrent_exactement_les_enfants_directs(g: FamilyGraph) -> None:
    for racine in _REFS:
        attendu = set(g.enfants_de.get(racine, ()))
        obtenu = {s.auteur for s in souches(g, racine)}
        assert obtenu == attendu
