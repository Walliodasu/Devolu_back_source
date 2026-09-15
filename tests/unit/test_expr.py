"""Évaluateur d'expressions restreint (`domain.expr`) — jamais de code arbitraire.

Chaque refus ci-dessous est une construction que `eval()` nu accepterait sans broncher ; c'est
tout l'intérêt de la liste blanche par arbre syntaxique plutôt que d'un filtrage par motif de
texte, qui se contournerait trivialement.
"""

from __future__ import annotations

from datetime import date

import pytest

from devolu.domain.errors import ExpressionInterdite
from devolu.domain.expr import evaluer

# ---------------------------------------------------------------------------
# Cas nominaux
# ---------------------------------------------------------------------------


def test_comparaison_simple() -> None:
    assert evaluer("montant > 10000", {"montant": 15000}) is True
    assert evaluer("montant > 10000", {"montant": 5000}) is False


def test_operateurs_booleens() -> None:
    assert evaluer("minorite and duree >= 5", {"minorite": True, "duree": 10}) is True
    assert evaluer("minorite or duree >= 10", {"minorite": False, "duree": 16}) is True


def test_arithmetique() -> None:
    assert evaluer("(a + b) * 2 >= 100", {"a": 30, "b": 20}) is True


def test_min_max_autorises() -> None:
    assert evaluer("min(a, b) < 10", {"a": 5, "b": 20}) is True
    assert evaluer("max(a, b) < 10", {"a": 5, "b": 20}) is False


def test_age_autorise() -> None:
    """La condition du bel-enfant (cas 12 du jeu de référence, ADR-015) : au moins 10 ans de
    prise en charge cumulée, calculés via `age()` sur les dates du contexte."""
    expression = "age(naissance, reference) >= 10"
    contexte = {"naissance": date(2002, 9, 15), "reference": date(2026, 9, 15)}
    assert evaluer(expression, contexte) is True


def test_resultat_toujours_booleen() -> None:
    assert evaluer("1 + 1", {}) is True  # 2 est vrai au sens de bool()
    assert evaluer("0", {}) is False


# ---------------------------------------------------------------------------
# Refus — chacun de ces cas passerait un `eval()` nu sans encombre.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('echo x')",
        "().__class__.__bases__[0].__subclasses__()",
        "os.system('echo x')",
        "montant.bit_length()",  # attribut
        "valeurs[0]",  # indexation
        "(lambda: 1)()",  # lambda
        "(x := 5) > 0",  # walrus
        "open('x').read()",  # appel non listé
        "print(montant)",  # appel non listé
        "eval('1')",  # appel non listé
        "montant if vrai else 0",  # IfExp, hors liste blanche
    ],
)
def test_constructions_interdites(expression: str) -> None:
    with pytest.raises(ExpressionInterdite):
        evaluer(expression, {"montant": 1, "valeurs": [1, 2], "vrai": True})


def test_syntaxe_invalide_leve_expression_interdite() -> None:
    with pytest.raises(ExpressionInterdite):
        evaluer("montant >", {"montant": 1})


def test_import_statement_rejete() -> None:
    with pytest.raises(ExpressionInterdite):
        evaluer("import os", {})


@pytest.mark.parametrize("nom_reserve", ["min", "max", "age"])
def test_contexte_ne_peut_pas_redefinir_un_nom_reserve(nom_reserve: str) -> None:
    """Régression trouvée par la vérification indépendante de la phase P2 : un `contexte`
    contenant une clé `age` (un nom de fait plausible dans le domaine) écrasait silencieusement
    la fonction réelle et provoquait un `TypeError` brut au lieu d'un `ExpressionInterdite`."""
    with pytest.raises(ExpressionInterdite, match=nom_reserve):
        evaluer(f"{nom_reserve}(1, 2)", {nom_reserve: 999, "autre": 1})


def test_expression_trop_profondement_imbriquee_est_rejetee_proprement() -> None:
    """Régression trouvée par la vérification indépendante de la phase P2 : une longue chaîne
    sans parenthèses (donc jamais bloquée par la limite de CPython sur les parenthèses imbriquées)
    provoquait un `RecursionError` non capturé dans `_verifier`."""
    expression_profonde = "1" + "+1" * 500
    with pytest.raises(ExpressionInterdite, match="imbriquée"):
        evaluer(expression_profonde, {})


def test_reference_a_builtins_ne_donne_pas_acces_au_module_reel() -> None:
    """`__builtins__` est syntaxiquement un nom ordinaire : la liste blanche ne le rejette pas
    en soi (elle n'interdit pas des identifiants précis, seulement des *constructions*). C'est
    l'espace d'exécution lui-même qui protège : `eval()` tourne avec `__builtins__: {}`, donc
    cette référence ne résout jamais qu'un dictionnaire vide, jamais le module `builtins` réel."""
    assert evaluer("__builtins__", {}) is False  # bool({}) est False
