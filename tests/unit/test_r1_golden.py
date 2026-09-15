"""R1 rejoué contre le jeu de référence (P1) — critère de sortie du plan : « la dévolution est
exacte sur les cas du POC ».

Cases 09 et 12 ne sont volontairement pas comparés ici : leur `attendu.quotes_parts` (vide) reflète
l'objet pédagogique du cas (assurance-vie isolée, legs hors dévolution ab intestat), pas la
dévolution civile brute que R1 calcule — les comparer directement produirait un faux échec.
"""

from __future__ import annotations

from datetime import date
from fractions import Fraction

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from tests.helpers_golden import charger_cas, construire_family_graph

AS_OF = date(2026, 9, 15)

_CAS_COMPARABLES = [
    "01-socle",
    "02-separation-de-biens",
    "03-representation-une-souche",
    "04-representation-deux-niveaux",
    "05-donation-12-ans",
    "06-donation-16-ans",
    "10-demembrement-67-ans",
]


def _fraction_depuis_texte(texte: str) -> Fraction:
    """Le jeu de référence (P1) écrit les fractions en texte ("1/3"), jamais en flottant
    (décision D4) — voir `eval/schema.py`, `ResultatAttendu.quotes_parts`."""
    numerateur, denominateur = texte.split("/")
    return Fraction(int(numerateur), int(denominateur))


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


@pytest.mark.parametrize("id_cas", _CAS_COMPARABLES)
def test_quotes_parts_correspondent_au_jeu_de_reference(
    id_cas: str, referentiel: ReferentielSnapshot
) -> None:
    cas = charger_cas(id_cas)
    g = construire_family_graph(cas.entree)
    option = cas.entree.option_conjoint

    devolution = resoudre_devolution(g, cas.entree.defunt, AS_OF, option, referentiel)

    assert len(devolution.variantes) == 1, (
        f"{id_cas} : plusieurs variantes retournées, alors que le cas fixe une option explicite"
    )
    obtenu = {h.ref: h.quote_part for h in devolution.variantes[0].heritiers}
    attendu = {
        ref: _fraction_depuis_texte(texte) for ref, texte in cas.attendu.quotes_parts.items()
    }
    assert obtenu == attendu, f"{id_cas} : quotes-parts R1 {obtenu} != jeu de référence {attendu}"
