"""R1 — invariants vérifiés par hypothesis sur des arbres familiaux générés aléatoirement (CDC
semaines 3-4).
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import FamilyGraph, LienEnfant, Personne
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import resoudre_devolution

AS_OF = date(2026, 9, 15)
_REFS_ENFANTS = tuple(f"e{i}" for i in range(6))


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


@st.composite
def _arbre_descendants(draw: st.DrawFn) -> FamilyGraph:
    """Un défunt et une forêt de descendants potentiels : chaque personne d'indice > 0 a 0 ou 1
    parent choisi parmi les personnes d'indice strictement inférieur (racine = défunt, indice 0),
    ce qui exclut tout cycle par construction. Statut vivant/mort tiré indépendamment."""
    n = len(_REFS_ENFANTS)
    refs = ("paul", *_REFS_ENFANTS)
    vivants = draw(st.lists(st.booleans(), min_size=n, max_size=n))
    liens: list[LienEnfant] = []
    for i in range(1, len(refs)):
        parent_idx = draw(st.integers(min_value=0, max_value=i - 1))
        liens.append(LienEnfant(enfant=refs[i], parent=refs[parent_idx]))
    personnes = {"paul": Personne(ref="paul", vivant=False)}
    personnes.update(
        {_REFS_ENFANTS[i]: Personne(ref=_REFS_ENFANTS[i], vivant=vivants[i]) for i in range(n)}
    )
    return FamilyGraph(personnes=personnes, liens_enfant=tuple(liens))


@given(g=_arbre_descendants())
@settings(max_examples=300)
def test_somme_des_quotes_parts_vaut_exactement_un(
    g: FamilyGraph, referentiel: ReferentielSnapshot
) -> None:
    try:
        devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)
    except ConfigurationNonGeree:
        return  # aucun descendant vivant ou représenté : hors invariant testé ici

    for variante in devolution.variantes:
        total = sum((h.quote_part for h in variante.heritiers), start=Fraction(0))
        assert total == Fraction(1), (
            f"somme des quotes-parts = {total}, pas 1, pour {[h.ref for h in variante.heritiers]}"
        )


@given(g=_arbre_descendants())
@settings(max_examples=300)
def test_reserve_plus_quotite_disponible_vaut_un(
    g: FamilyGraph, referentiel: ReferentielSnapshot
) -> None:
    try:
        devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)
    except ConfigurationNonGeree:
        return

    for variante in devolution.variantes:
        assert variante.reserve + variante.quotite_disponible == Fraction(1)


@given(g=_arbre_descendants())
@settings(max_examples=300)
def test_une_souche_recoit_exactement_la_part_de_son_auteur(
    g: FamilyGraph, referentiel: ReferentielSnapshot
) -> None:
    """La part totale des représentants d'une souche (qu'ils soient un seul ou plusieurs) doit
    toujours sommer à la même valeur que si l'auteur de la souche avait été seul et vivant."""
    try:
        devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)
    except ConfigurationNonGeree:
        return

    for variante in devolution.variantes:
        nb_souches = len(
            {h.souche or h.ref for h in variante.heritiers if h.lien_parente == "enfant"}
        )
        if nb_souches == 0:
            continue
        part_attendue_par_souche = Fraction(1, nb_souches)

        par_souche: dict[str, Fraction] = {}
        for h in variante.heritiers:
            if h.lien_parente != "enfant":
                continue
            cle = h.souche or h.ref
            par_souche[cle] = par_souche.get(cle, Fraction(0)) + h.quote_part

        for part in par_souche.values():
            assert part == part_attendue_par_souche


@given(g=_arbre_descendants())
@settings(max_examples=200)
def test_jamais_de_doublon_dans_les_heritiers(
    g: FamilyGraph, referentiel: ReferentielSnapshot
) -> None:
    try:
        devolution = resoudre_devolution(g, "paul", AS_OF, "sans_objet", referentiel)
    except ConfigurationNonGeree:
        return

    for variante in devolution.variantes:
        refs = [h.ref for h in variante.heritiers]
        assert len(refs) == len(set(refs))
