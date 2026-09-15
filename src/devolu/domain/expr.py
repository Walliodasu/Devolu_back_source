"""Évaluateur d'expressions restreint — jamais `eval` sur une entrée non vérifiée.

Sert à évaluer les `Condition` du référentiel (durée de prise en charge d'un bel-enfant, seuil de
minorité, cumul d'un abattement handicap...) sans jamais exécuter de code Python arbitraire.
Chaque nœud de l'arbre syntaxique de l'expression est vérifié contre une liste blanche avant toute
exécution ; toute construction hors de cette liste — import, attribut, indexation, lambda,
affectation, walrus, appel à une fonction non listée — lève `ExpressionInterdite`.
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from typing import Any

from devolu.domain.errors import ExpressionInterdite
from devolu.domain.values import age_revolu

_NOEUDS_AUTORISES: tuple[type[ast.AST], ...] = (
    ast.Expression,
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.BoolOp,
    ast.And,
    ast.Or,
    ast.Compare,
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.BinOp,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.UnaryOp,
    ast.USub,
    ast.UAdd,
    ast.Not,
    ast.Call,
)

# Les seuls appels autorisés dans une expression de `Condition`. `age` calcule un âge révolu à
# partir d'une date de naissance et d'une date de référence (voir `domain.values.age_revolu`),
# ce qui couvre les conditions de minorité sans qu'une expression ait besoin d'accéder à une
# méthode ou un attribut — chose que la liste blanche interdit par ailleurs.
_FONCTIONS_AUTORISEES: Mapping[str, object] = {
    "min": min,
    "max": max,
    "age": age_revolu,
}


# Profondeur maximale de l'arbre syntaxique vérifié par `_verifier`. Une `Condition` du
# référentiel n'a aucune raison légitime de dépasser cette profondeur ; la borner explicitement
# convertit un `RecursionError` non maîtrisé (trouvé par la vérification indépendante de la
# phase P2, via une longue chaîne `1+1+1+...` sans parenthèses) en `ExpressionInterdite` propre.
_PROFONDEUR_MAXIMALE = 50


def _verifier(noeud: ast.AST, profondeur: int = 0) -> None:
    if profondeur > _PROFONDEUR_MAXIMALE:
        raise ExpressionInterdite(
            f"expression trop profondément imbriquée (> {_PROFONDEUR_MAXIMALE} niveaux)"
        )
    if not isinstance(noeud, _NOEUDS_AUTORISES):
        raise ExpressionInterdite(
            f"construction interdite dans une condition : {type(noeud).__name__}"
        )
    if isinstance(noeud, ast.Call) and not (
        isinstance(noeud.func, ast.Name) and noeud.func.id in _FONCTIONS_AUTORISEES
    ):
        raise ExpressionInterdite("seuls les appels à min(), max() et age() sont autorisés")
    for enfant in ast.iter_child_nodes(noeud):
        _verifier(enfant, profondeur + 1)


def evaluer(expression: str, contexte: Mapping[str, Any]) -> bool:
    """Évalue `expression` (le champ `expression` d'une `Condition` du référentiel) avec
    `contexte` comme seules variables disponibles.

    Lève `ExpressionInterdite` pour toute construction hors de la liste blanche, avant même
    d'exécuter quoi que ce soit : l'arbre syntaxique complet est vérifié récursivement en premier.
    L'appel `eval()` qui suit n'exécute donc jamais que ce qui a déjà été validé nœud par nœud, et
    reçoit un espace de noms sans aucun accès aux builtins (`__builtins__: {}`).
    """
    # Un `contexte` qui redéfinirait `min`/`max`/`age` écraserait silencieusement la fonction
    # réelle dans l'espace de noms d'exécution ci-dessous — `_verifier` ne contrôle que le *nom*
    # syntaxique d'un appel, jamais la valeur qui lui sera effectivement liée. Trouvé par la
    # vérification indépendante de la phase P2 (produisait un `TypeError` brut, non un
    # `ExpressionInterdite`, sur un contexte contenant par exemple une clé `age`).
    collisions = set(contexte) & set(_FONCTIONS_AUTORISEES)
    if collisions:
        raise ExpressionInterdite(
            f"le contexte ne peut pas redéfinir un nom réservé : {sorted(collisions)}"
        )

    try:
        arbre = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ExpressionInterdite(f"expression syntaxiquement invalide : {expression!r}") from exc

    _verifier(arbre)

    code = compile(arbre, filename="<condition>", mode="eval")
    resultat = eval(code, {"__builtins__": {}}, {**_FONCTIONS_AUTORISEES, **contexte})
    return bool(resultat)
