"""Le jalon décisif du plan (L5, « ⭐⭐ ») : R1 + R2 + R3 rejoués contre les 9 cas du jeu de
référence, sans aucun appel réseau (`socket_disabled` — pytest-socket), pour un résultat exact « au
centime ». C'est la mesure du critère de sortie `poe eval = 9/9`.

Stratégie de comparaison : `Fiscalite.par_heritier` peut contenir, pour une même personne, plusieurs
entrées quand plusieurs canaux de transmission se combinent (succession civile ET assurance-vie,
cas 09) — jamais le cas inverse dans le jeu de référence, qui documente un seul total par
bénéficiaire. Les entrées agrégées ici somment donc, par `heritier_ref`, tous les canaux dont la
part brute est non nulle (un canal à `part_brute == 0`, ex. la part civile d'un bénéficiaire
d'assurance-vie dont le défunt n'avait aucun autre bien, n'ajoute aucune information et n'est pas
documenté séparément dans `eval/cases/*.json`).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import Fiscalite, calculer_droits
from tests.helpers_golden import charger_cas, construire_family_graph

pytestmark = pytest.mark.usefixtures("socket_disabled")

_CAS_IDS = [
    "01-socle",
    "02-separation-de-biens",
    "03-representation-une-souche",
    "04-representation-deux-niveaux",
    "05-donation-12-ans",
    "06-donation-16-ans",
    "09-assurance-vie-eclatee",
    "10-demembrement-67-ans",
    "12-bel-enfant",
]


@dataclass(frozen=True)
class _Agrege:
    part_brute: Decimal
    abattement_residuel: Decimal
    part_taxable: Decimal
    droits_dus: Decimal


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def _resoudre(id_cas: str, referentiel: ReferentielSnapshot) -> Fiscalite:
    cas = charger_cas(id_cas)
    entree = cas.entree
    graphe = construire_family_graph(entree)

    variante = None
    liquidation = None
    try:
        devolution = resoudre_devolution(
            graphe, entree.defunt, entree.as_of, entree.option_conjoint, referentiel
        )
        # Le POC ne compare que des cas à variante unique (voir tests/unit/test_r1_golden.py) :
        # aucun des 9 cas n'exerce l'option non tranchée du conjoint (D7).
        variante = devolution.variantes[0]
        liquidation = liquider(graphe, entree.defunt, variante, entree.as_of, referentiel)
    except ConfigurationNonGeree:
        # Cas 12 : aucun descendant dans le graphe (ordre 1 seul géré, périmètre POC) — la
        # transmission passe entièrement par le legs, hors dévolution ab intestat.
        pass

    return calculer_droits(graphe, entree.defunt, entree.as_of, referentiel, variante, liquidation)


def _agreger_par_heritier(fiscalite: Fiscalite) -> dict[str, _Agrege]:
    brut: dict[str, dict[str, Decimal]] = {}
    for dh in fiscalite.par_heritier:
        if dh.part_brute == 0:
            continue
        champs = brut.setdefault(
            dh.heritier_ref,
            {
                "part_brute": Decimal("0"),
                "abattement_residuel": Decimal("0"),
                "part_taxable": Decimal("0"),
                "droits_dus": Decimal("0"),
            },
        )
        champs["part_brute"] += dh.part_brute
        champs["abattement_residuel"] += dh.abattement_residuel
        champs["part_taxable"] += dh.part_taxable
        champs["droits_dus"] += dh.droits_dus
    return {ref: _Agrege(**champs) for ref, champs in brut.items()}


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_masse_civile_au_centime(id_cas: str, referentiel: ReferentielSnapshot) -> None:
    cas = charger_cas(id_cas)
    entree = cas.entree
    graphe = construire_family_graph(entree)
    try:
        devolution = resoudre_devolution(
            graphe, entree.defunt, entree.as_of, entree.option_conjoint, referentiel
        )
        liquidation = liquider(
            graphe, entree.defunt, devolution.variantes[0], entree.as_of, referentiel
        )
        masse_civile = liquidation.masse_civile.total
    except ConfigurationNonGeree:
        masse_civile = Decimal("0")
    assert masse_civile == cas.attendu.masse_civile, id_cas


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_assiette_fiscale_au_centime(id_cas: str, referentiel: ReferentielSnapshot) -> None:
    fiscalite = _resoudre(id_cas, referentiel)
    cas = charger_cas(id_cas)
    assert fiscalite.assiette_fiscale == cas.attendu.assiette_fiscale, id_cas


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_total_droits_au_centime(id_cas: str, referentiel: ReferentielSnapshot) -> None:
    fiscalite = _resoudre(id_cas, referentiel)
    cas = charger_cas(id_cas)
    assert fiscalite.total == cas.attendu.total_droits, id_cas


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_droits_par_heritier_au_centime(id_cas: str, referentiel: ReferentielSnapshot) -> None:
    fiscalite = _resoudre(id_cas, referentiel)
    cas = charger_cas(id_cas)
    agrege = _agreger_par_heritier(fiscalite)

    for attendu in cas.attendu.droits_par_heritier:
        obtenu = agrege.get(attendu.heritier_ref)
        assert obtenu is not None, f"{id_cas} : aucun droit calculé pour {attendu.heritier_ref!r}"
        assert obtenu.part_brute == attendu.part_brute, (
            f"{id_cas}/{attendu.heritier_ref} : part_brute {obtenu.part_brute} "
            f"!= {attendu.part_brute}"
        )
        assert obtenu.abattement_residuel == attendu.abattement_residuel, (
            f"{id_cas}/{attendu.heritier_ref} : abattement_residuel {obtenu.abattement_residuel} "
            f"!= {attendu.abattement_residuel}"
        )
        assert obtenu.part_taxable == attendu.part_taxable, (
            f"{id_cas}/{attendu.heritier_ref} : part_taxable {obtenu.part_taxable} "
            f"!= {attendu.part_taxable}"
        )
        assert obtenu.droits_dus == attendu.droits_dus, (
            f"{id_cas}/{attendu.heritier_ref} : droits_dus {obtenu.droits_dus} "
            f"!= {attendu.droits_dus}"
        )
