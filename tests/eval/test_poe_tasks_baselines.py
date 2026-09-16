"""Les trois tâches `poe` ajoutées pour le comparatif (`pyproject.toml`, `[tool.poe.tasks]`)
pointent chacune un `main` par script (`eval.baselines.llm_seul:main`,
`eval.baselines.rag_vectoriel:main`, `eval.rapport:main`). Ce test ne les exécute jamais — les
trois appellent un vrai LLM et échoueraient sans `DEVOLU_LLM_API_KEY` — il vérifie seulement que la
cible existe et est appelable, pour détecter immédiatement une tâche `poe` qui pointerait un module
renommé ou une fonction supprimée, plutôt que de le découvrir seulement à l'exécution manuelle de
`poe eval-llm-seul`.
"""

from __future__ import annotations

from eval.baselines import llm_seul, rag_vectoriel

from eval import rapport


def test_les_trois_cibles_poe_du_comparatif_exposent_un_main_appelable() -> None:
    assert callable(llm_seul.main)
    assert callable(rag_vectoriel.main)
    assert callable(rapport.main)
