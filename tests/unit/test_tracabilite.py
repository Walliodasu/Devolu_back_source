"""Traçabilité (CLAUDE.md : « chaque montant remonte à un article de loi versionné ») — chaque
`LigneCalcul` produite en rejouant les 9 cas du jeu de référence à travers R1 + R2 + R3 doit se
résoudre à une citation réelle du référentiel, jamais une référence fantôme.

R1 ne produit aucune `LigneCalcul` (il ne fait que fonder chaque héritier via
`HeritierDevolution.fondement_article`, repris tel quel par la `LigneCalcul` "Part brute" de R2 —
voir `r2_liquidation.liquider`) : seuls R2 et R3 sont donc parcourus ici.

Le style d'écriture des articles dans `LigneCalcul.article` est délibérément la prose lisible par
un juriste (voir `domain/trace.py`, docstring de `LigneCalcul` : "ex. CGI art. 779, I"), jamais le
code interne du référentiel (`"CGI-779"`) — sauf pour les lignes qui recopient directement le
`article_code` d'un objet du référentiel (abattement, barème, exonération), qui est déjà sous forme
de code. `_CODES_PAR_ARTICLE` fait le pont entre les deux : une table close, tenue à la main, sur
l'ensemble fini des chaînes que R2 et R3 peuvent produire — un article non enregistré ici fait
échouer le test plutôt que de passer silencieusement, exactement le comportement voulu si R2/R3
gagnent une nouvelle citation sans que cette table ne soit mise à jour en même temps.
"""

from __future__ import annotations

import re

import pytest

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import Fiscalite, calculer_droits
from devolu.domain.trace import LigneCalcul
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

# Prose (LigneCalcul.article) -> code(s) réel(s) du référentiel (articles.yaml). Un article civil
# à double fondement (représentation) cite les deux codes qu'il recouvre.
_CODES_PAR_ARTICLE: dict[str, tuple[str, ...]] = {
    "C. civ. art. 617": ("CCIV-617",),
    "C. civ. art. 734": ("CCIV-734",),
    "C. civ. art. 751, 753": ("CCIV-751", "CCIV-753"),
    "C. civ. art. 757": ("CCIV-757",),
    "C. civ. art. 922": ("CCIV-922",),
    "C. civ. art. 1401": ("CCIV-1401",),
    "C. civ. art. 1536": ("CCIV-1536",),
    "CGI art. 669": ("CGI-669",),
    "CGI art. 757 B": ("CGI-757-B",),
    "CGI art. 784": ("CGI-784",),
}

# Codes internes du référentiel déjà rencontrés tels quels (recopiés depuis `article_code` d'un
# objet du référentiel — abattement, barème, exonération) : reconnus directement, sans passer par
# la table de correspondance ci-dessus.
_CODE_BRUT = re.compile(r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")


@pytest.fixture(scope="module")
def referentiel() -> ReferentielSnapshot:
    return ReferentielSnapshot()


def _toutes_les_lignes(id_cas: str, referentiel: ReferentielSnapshot) -> list[LigneCalcul]:
    cas = charger_cas(id_cas)
    entree = cas.entree
    graphe = construire_family_graph(entree)

    lignes: list[LigneCalcul] = []
    variante = None
    liquidation = None
    try:
        devolution = resoudre_devolution(
            graphe, entree.defunt, entree.as_of, entree.option_conjoint, referentiel
        )
        variante = devolution.variantes[0]
        liquidation = liquider(graphe, entree.defunt, variante, entree.as_of, referentiel)
        lignes.extend(liquidation.lignes)
        lignes.extend(liquidation.masse_civile.lignes)
    except ConfigurationNonGeree:
        pass

    fiscalite: Fiscalite = calculer_droits(
        graphe, entree.defunt, entree.as_of, referentiel, variante, liquidation
    )
    lignes.extend(fiscalite.lignes)
    for dh in fiscalite.par_heritier:
        lignes.extend(dh.lignes)
    return lignes


def _codes_pour(article: str) -> tuple[str, ...]:
    if article in _CODES_PAR_ARTICLE:
        return _CODES_PAR_ARTICLE[article]
    if _CODE_BRUT.match(article):
        return (article,)
    raise AssertionError(
        f"article {article!r} non enregistré dans _CODES_PAR_ARTICLE — voir la docstring du "
        "module : toute nouvelle citation produite par R2/R3 doit y être ajoutée explicitement."
    )


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_chaque_ligne_calcul_cite_un_article_reel(
    id_cas: str, referentiel: ReferentielSnapshot
) -> None:
    for ligne in _toutes_les_lignes(id_cas, referentiel):
        codes = _codes_pour(ligne.article)
        citations = referentiel.citations(codes)
        assert len(citations) == len(codes), (
            f"{id_cas} : {ligne.article!r} (codes {codes}) — "
            f"{len(citations)}/{len(codes)} citation(s) trouvée(s) dans le référentiel"
        )
        for citation in citations:
            assert citation.extrait.strip(), (
                f"{id_cas} : citation vide pour {citation.article_code}"
            )
            assert citation.url.startswith("https://"), (
                f"{id_cas} : URL de citation invalide pour {citation.article_code}"
            )


@pytest.mark.parametrize("id_cas", _CAS_IDS)
def test_chaque_ligne_a_un_montant_et_un_libelle(
    id_cas: str, referentiel: ReferentielSnapshot
) -> None:
    """Une ligne sans libellé ou avec un montant absent serait une preuve muette — contraire au
    principe même de `LigneCalcul` (voir `domain/trace.py`)."""
    for ligne in _toutes_les_lignes(id_cas, referentiel):
        assert ligne.libelle.strip(), f"{id_cas} : ligne sans libellé (article {ligne.article})"
        assert ligne.montant is not None, f"{id_cas} : ligne sans montant ({ligne.libelle!r})"
