"""`IndexTfIdf` est le seul élément « vectoriel » de la baseline RAG
(`eval/baselines/rag_vectoriel.py`) — volontairement TF-IDF pur Python plutôt qu'un modèle
d'embeddings tiers (décision Q1, 0 € sans GCP, voir la docstring du module). Ce test construit un
tout petit corpus à la main plutôt que de charger `referentiel/*.yaml` : le comportement de
similarité lexicale ne dépend pas du contenu réel du référentiel, et un corpus fixe garde le test
rapide et déterministe même si le référentiel grossit.

`evaluer_cas` est testé séparément avec un `LLMRouter` factice (`tests/helpers_llm.py`, déjà utilisé
par les tests P6) : aucun réseau, aucune clé API, seulement la construction du prompt (extraits +
récit) et le report du montant attendu du cas.
"""

from __future__ import annotations

from eval.baselines.rag_vectoriel import IndexTfIdf, Passage, evaluer_cas
from eval.harness import charger_cas

from tests.helpers_llm import LLMFactice

_PASSAGES = [
    Passage(
        article_code="ART-USUFRUIT",
        texte="La valeur de l'usufruit est déterminée par un barème fondé sur l'âge de "
        "l'usufruitier.",
    ),
    Passage(
        article_code="ART-ABATTEMENT",
        texte="Abattement de 100 000 euros sur la part de chacun des enfants vivants ou "
        "représentés.",
    ),
    Passage(
        article_code="ART-ASSURANCE-VIE",
        texte="Les sommes versées au bénéficiaire d'un contrat d'assurance-vie échappent aux "
        "droits de succession dans certaines limites selon l'âge du souscripteur au versement "
        "des primes.",
    ),
]


def test_top_k_renvoie_le_passage_le_plus_proche_lexicalement_en_tete() -> None:
    index = IndexTfIdf(_PASSAGES)

    resultat = index.top_k("Quel est le barème de l'usufruit selon l'âge de l'usufruitier ?", k=1)

    assert resultat[0].article_code == "ART-USUFRUIT"


def test_top_k_classe_le_passage_assurance_vie_en_tete_pour_une_requete_dediee() -> None:
    index = IndexTfIdf(_PASSAGES)

    resultat = index.top_k(
        "Un contrat d'assurance-vie a été alimenté par des primes versées avant l'âge de 70 ans.",
        k=1,
    )

    assert resultat[0].article_code == "ART-ASSURANCE-VIE"


def test_top_k_respecte_k() -> None:
    index = IndexTfIdf(_PASSAGES)

    resultat = index.top_k("usufruit abattement assurance-vie", k=2)

    assert len(resultat) == 2


def test_evaluer_cas_rag_renvoie_le_montant_attendu_du_cas_et_construit_le_prompt() -> None:
    cas = next(c for c in charger_cas() if c.id == "01-socle")
    index = IndexTfIdf(_PASSAGES)
    llm = LLMFactice()

    resultat = evaluer_cas(cas, llm, index)

    assert resultat.montant_attendu == cas.attendu.total_droits
    assert resultat.cas is cas
    assert len(llm.prompts) == 1
    # Le prompt embarque à la fois le récit du cas et au moins un extrait du corpus retrouvé.
    assert "paul" in llm.prompts[0]
    assert "ART-" in llm.prompts[0]
