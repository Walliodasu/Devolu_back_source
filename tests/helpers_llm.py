"""Un `LLMRouter` factice pour les tests de la phase P6 — jamais d'appel réseau ni de clé API.

Volontairement minimal : il ne fait que renvoyer un texte déterministe et sans chiffre (`_TEXTE`),
pour que les tests qui l'utilisent restent sur ce qu'ils vérifient réellement — la détection
déterministe des constats, l'application de la réponse, le filtrage du citateur — jamais le
contenu réel d'une reformulation LLM, qui n'a pas à être testé sans un vrai modèle.
"""

from __future__ import annotations

from devolu.ports.llm import AliasModele

_TEXTE = "Question ou reponse simulee, sans chiffre a verifier."


class LLMFactice:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def completion(self, *, alias: AliasModele, prompt: str) -> str:
        self.prompts.append(prompt)
        return _TEXTE
