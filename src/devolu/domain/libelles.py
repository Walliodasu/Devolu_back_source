"""Écriture française des nombres dans les libellés et détails de `LigneCalcul`.

Un détail de calcul est lu par une personne, pas par une machine : « 800 000 € x 1/2 » et non
« 800000 € x 1/2 ». Ces fonctions ne servent qu'au texte — le montant lui-même reste un `Decimal`
exact dans `LigneCalcul.montant`, jamais reconstruit depuis ce texte.
"""

from __future__ import annotations

import re
from decimal import Decimal

# Espace fine insécable (U+202F) : le séparateur de milliers typographique français.
ESPACE_FINE = chr(0x202F)


def euros(montant: Decimal) -> str:
    """« 8 072 », « 403,60 », « 87 500,125 » : écriture française d'un montant pour un libellé —
    à partir du `Decimal` exact, jamais d'un `float`, et sans arrondir ce que la valeur ne dit
    pas. Des centimes s'écrivent toujours sur deux chiffres (« 403,60 » et non « 403,6 »)."""
    if montant == 0:
        montant = abs(montant)  # jamais « -0 » (Decimal('-0') existe)
    entier, _, decimales = format(montant.normalize(), "f").partition(".")
    decimales = decimales.ljust(2, "0") if decimales else ""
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


_CODE_ARTICLE = re.compile(r"^(CGI|CCIV)-([0-9A-Za-z]+(?:-[0-9A-Za-z]+)*)$")


def article_lisible(article: str) -> str:
    """« CGI-779 » → « CGI art. 779 », « CGI-796-0-bis » → « CGI art. 796-0 bis », « CCIV-1401 » →
    « C. civ. art. 1401 ». Le code du référentiel est la bonne clé technique, mais un texte destiné
    à une personne cite l'article comme un juriste l'écrit. Toute autre écriture (déjà de la prose)
    est rendue telle quelle. Même règle que `articleLisible` côté front."""
    code = _CODE_ARTICLE.match(article.strip())
    if code is None:
        return article
    texte, reste = code.groups()
    morceaux = reste.split("-")
    if len(morceaux) > 1 and morceaux[-1].isalpha():
        numero = f"{'-'.join(morceaux[:-1])} {morceaux[-1]}"
    else:
        numero = "-".join(morceaux)
    return f"CGI art. {numero}" if texte == "CGI" else f"C. civ. art. {numero}"
