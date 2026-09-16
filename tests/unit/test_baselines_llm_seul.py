"""`eval.baselines.llm_seul.evaluer_cas` est le cœur de la baseline « LLM seul » (CDC §2.9) : un
récit du cas, sans référentiel ni graphe, soumis tel quel au LLM. Testé ici avec `LLMFactice`
(`tests/helpers_llm.py`, même fixture que les tests P6) — aucun réseau, aucune clé API — pour
vérifier que le prompt est bien construit à partir du récit du cas (pas d'un texte générique) et
que le résultat porte le bon montant attendu, indépendamment de ce que répondrait un vrai modèle.
"""

from __future__ import annotations

from eval.baselines.llm_seul import evaluer_cas
from eval.harness import charger_cas

from tests.helpers_llm import LLMFactice


def test_evaluer_cas_renvoie_le_montant_attendu_du_cas() -> None:
    cas = next(c for c in charger_cas() if c.id == "01-socle")
    llm = LLMFactice()

    resultat = evaluer_cas(cas, llm)

    assert resultat.cas is cas
    assert resultat.montant_attendu == cas.attendu.total_droits


def test_evaluer_cas_construit_un_prompt_a_partir_du_recit_du_cas() -> None:
    cas = next(c for c in charger_cas() if c.id == "01-socle")
    llm = LLMFactice()

    evaluer_cas(cas, llm)

    assert len(llm.prompts) == 1
    prompt = llm.prompts[0]
    assert "paul" in prompt
    assert "claire" in prompt
    assert cas.entree.as_of.isoformat() in prompt
    # Le référentiel structuré (articles, barèmes) n'a rien à faire dans cette baseline — c'est
    # précisément ce qui la distingue de `rag_vectoriel.evaluer_cas`.
    assert "CGI" not in prompt


def test_evaluer_cas_ne_reutilise_pas_une_reponse_d_un_autre_cas() -> None:
    """Deux cas différents doivent produire deux prompts différents — un garde-fou simple contre
    un gabarit qui oublierait d'interpoler le récit."""
    cas_a = next(c for c in charger_cas() if c.id == "01-socle")
    cas_b = next(c for c in charger_cas() if c.id == "12-bel-enfant")
    llm = LLMFactice()

    evaluer_cas(cas_a, llm)
    evaluer_cas(cas_b, llm)

    assert llm.prompts[0] != llm.prompts[1]
