"""Écriture française des nombres dans les libellés et détails de `LigneCalcul`.

Un détail de calcul est lu par une personne, pas par une machine : « 800 000 € x 1/2 » et non
« 800000 € x 1/2 ». Ces fonctions ne servent qu'au texte — le montant lui-même reste un `Decimal`
exact dans `LigneCalcul.montant`, jamais reconstruit depuis ce texte.
"""

from __future__ import annotations

from decimal import Decimal

# Espace fine insécable (U+202F) : le séparateur de milliers typographique français.
ESPACE_FINE = chr(0x202F)


def euros(montant: Decimal) -> str:
    """« 8 072 », « 87 500,5 » : écriture française d'un montant pour un libellé — à partir du
    `Decimal` exact, jamais d'un `float`, et sans arrondir ce que la valeur ne dit pas."""
    entier, _, decimales = format(montant.normalize(), "f").partition(".")
    signe = "-" if entier.startswith("-") else ""
    chiffres = entier.lstrip("-")
    groupes: list[str] = []
    while chiffres:
        groupes.insert(0, chiffres[-3:])
        chiffres = chiffres[:-3]
    texte = signe + ESPACE_FINE.join(groupes or ["0"])
    return f"{texte},{decimales}" if decimales else texte


def pourcentage(taux: Decimal) -> str:
    """0.05 → « 5 », 0.3125 → « 31,25 »."""
    return format((taux * 100).normalize(), "f").replace(".", ",")
