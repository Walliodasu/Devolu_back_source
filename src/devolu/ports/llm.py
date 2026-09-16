"""Port du LLM — phase P6. Le domaine et les résolveurs n'en dépendent jamais : seuls
`agents/nodes/*` l'utilisent, et uniquement pour **formuler** du texte, jamais pour calculer ni
décider (voir CLAUDE.md, « Le LLM ne calcule ni ne décide jamais »).

Deux alias plutôt qu'un nom de modèle en dur dans les nœuds : changer de fournisseur ou de palier
(`fast`/`strong`) reste une ligne de `.env` (`adapters/llm/router.py`, décision Q1 — 0 € sans GCP).
"""

from __future__ import annotations

from typing import Literal, Protocol

AliasModele = Literal["fast", "strong"]


class LLMRouter(Protocol):
    def completion(self, *, alias: AliasModele, prompt: str) -> str:
        """Renvoie le texte produit par le modèle `alias` pour `prompt`. Aucune structure de
        retour autre que du texte brut : le découpage en phrases sourcées revient au citateur
        (`agents/nodes/citator.py`), jamais au LLM lui-même."""
        ...
