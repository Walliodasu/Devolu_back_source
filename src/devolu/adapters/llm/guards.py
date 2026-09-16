"""Garde-fou de contenu de prompt — **redondant avec la décision D5, et c'est voulu** (voir
`.claude/TODO.md`, L7).

D5/ADR-005 garantit déjà qu'aucun prénom n'entre dans `FamilyGraph` : seule une `Ref` opaque
identifie une personne, et l'API refuse tout champ `alias`/`prenom` (`extra="forbid"`). Ce module
n'ajoute donc pas une protection supplémentaire au sens strict — il vérifie, juste avant l'appel
LLM, que chaque valeur *dynamique* qu'un nœud interpole dans un gabarit de prompt correspond bien
à l'une des trois formes autorisées (une référence opaque, un montant, un code d'article). Si D5
échouait un jour (un champ mal filtré quelque part en amont), c'est la seule haie qui resterait
entre cette donnée et un appel réseau vers Gemini — d'où la redondance assumée.

Ne valide que les valeurs interpolées, jamais le gabarit lui-même (le texte fixe qui les entoure
est écrit par le code, jamais par une entrée utilisateur) : `agents/nodes/*` doit donc toujours
passer par `valider_valeurs` avec la liste exacte des fragments dynamiques, jamais avec le prompt
complet déjà assemblé.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation

from devolu.domain.errors import DomainError

# Convention observée dans le jeu de référence et le domaine (`Ref = str`, voir `domain.values`) :
# minuscules, chiffres, underscore, jamais d'espace ni de majuscule — un prénom ("Jean",
# "Marie-Louise") ne peut pas s'y conformer par construction.
_PATTERN_REF = re.compile(r"^[a-z][a-z0-9_]*$")

# Les deux formes de citation d'article utilisées dans tout le référentiel (voir
# `referentiel/articles.yaml`, `referentiel/citations.yaml`) : "CGI art. 779, I" ou
# "C. civ. art. 757".
_PATTERN_ARTICLE = re.compile(r"^(CGI|C\. civ\.) art\. [0-9A-Za-zÀ-ÿ°,\.\s-]+$")


class PromptRefuse(DomainError):
    """Une valeur destinée à un prompt LLM ne correspond à aucune forme autorisée (référence
    opaque, montant, code d'article) — le prompt n'est jamais envoyé."""


# Deux caracteres construits via chr() plutot qu'ecrits en clair dans le source : le signe euro
# et l'espace insecable fine (U+202F, convention francaise de separation des milliers) sont
# visuellement ambigus avec d'autres caracteres une fois dans un editeur -- ruff (RUF001) le
# signale a raison ; chr() rend l'intention explicite sans dependre du rendu de l'editeur.
_SIGNE_EURO = chr(0x20AC)
_ESPACE_INSECABLE_FINE = chr(0x202F)


def _est_montant(valeur: str) -> bool:
    nettoye = valeur.replace(_SIGNE_EURO, "").replace(" ", "")
    nettoye = nettoye.replace(_ESPACE_INSECABLE_FINE, "").replace(",", ".")
    if not nettoye:
        return False
    try:
        Decimal(nettoye)
    except InvalidOperation:
        return False
    return True


def valider_valeurs(valeurs: Sequence[str]) -> None:
    """Lève `PromptRefuse` à la première valeur qui n'est ni une `Ref`, ni un montant, ni un code
    d'article. Ne fait rien d'autre : c'est aux nœuds appelants de ne jamais envoyer le prompt
    assemblé si cette fonction a levé."""
    for valeur in valeurs:
        if _PATTERN_REF.match(valeur) or _PATTERN_ARTICLE.match(valeur) or _est_montant(valeur):
            continue
        raise PromptRefuse(
            f"valeur refusee dans un prompt LLM (ni ref, ni montant, ni article) : {valeur!r}"
        )
