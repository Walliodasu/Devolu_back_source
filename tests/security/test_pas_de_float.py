"""`float` ne doit jamais apparaître dans `domain/` — voir CLAUDE.md et ADR-004.

Les quotes-parts civiles sont des `Fraction` exactes, les montants des `Decimal` : un seul
`float` glissé dans une conversion ou une annotation suffirait à casser l'exactitude au centime
promise par le cahier des charges (NFR Déterminisme). Ce test scanne le code source réel — les
docstrings et commentaires, où le mot « float » peut légitimement apparaître en prose pour
expliquer cette règle (comme dans ce fichier-ci), sont exclus de la recherche.
"""

from __future__ import annotations

import re
from pathlib import Path

DOMAIN = Path(__file__).parent.parent.parent / "src" / "devolu" / "domain"

_DOCSTRING = re.compile(r'("""(?:.|\n)*?"""|\'\'\'(?:.|\n)*?\'\'\')')
_COMMENTAIRE = re.compile(r"#.*")
_APPEL_FLOAT = re.compile(r"\bfloat\s*\(")
_ANNOTATION_FLOAT = re.compile(r"(:|->)\s*float\b")
# Un littéral flottant nu (`0.6`, `.5`, `1e3`) est la façon la plus naturelle d'introduire un
# `float` en Python — plus naturelle que `float(...)` — et le motif ci-dessus ne la détectait pas
# du tout avant la vérification indépendante de la phase P2, qui l'a démontré avec `TAUX = 0.6`
# et `Decimal(1.1)` (ce dernier étant doublement fautif : un littéral flottant *et* le piège
# classique où `Decimal(1.1)` diffère de `Decimal("1.1")`).
_LITTERAL_FLOTTANT = re.compile(r"\b\d+\.\d+\b|\b\.\d+\b|\b\d+[eE][+-]?\d+\b")


def _fichiers_python() -> list[Path]:
    fichiers = sorted(DOMAIN.rglob("*.py"))
    assert fichiers, f"aucun fichier .py trouvé dans {DOMAIN}"
    return fichiers


def _code_sans_prose(contenu: str) -> str:
    """Retire les docstrings puis les commentaires, pour ne garder que du code exécutable."""
    sans_docstrings = _DOCSTRING.sub("", contenu)
    return _COMMENTAIRE.sub("", sans_docstrings)


def test_aucun_float_dans_le_domaine() -> None:
    fautifs: list[str] = []
    for fichier in _fichiers_python():
        code = _code_sans_prose(fichier.read_text(encoding="utf-8"))
        if _APPEL_FLOAT.search(code) or _ANNOTATION_FLOAT.search(code):
            fautifs.append(f"{fichier} (appel ou annotation float)")
        for correspondance in _LITTERAL_FLOTTANT.finditer(code):
            fautifs.append(f"{fichier} : littéral flottant {correspondance.group()!r}")
    assert not fautifs, "`float` détecté dans domain/ :\n" + "\n".join(fautifs)


def test_le_detecteur_lui_meme_fonctionne() -> None:
    """Garde-fou sur le test précédent : si `_code_sans_prose` ou les motifs regressaient au
    point de ne plus rien détecter, ce test échouerait avant que le premier ne devienne inutile
    en silence."""
    exemple_appel = "montant = float(valeur)\n"
    exemple_annotation = "def f(x: float) -> float:\n    return x\n"
    exemple_retour = "def g() -> float:\n    return 1.0\n"
    exemple_litteral_nu = "TAUX = 0.6\n"
    exemple_decimal_piege = "montant = Decimal(1.1)\n"
    exemple_exposant = "seuil = 1e3\n"
    exemple_prose = '"""Un montant ne doit jamais être un float."""\n# jamais de float ici\n'

    assert _APPEL_FLOAT.search(_code_sans_prose(exemple_appel))
    assert _ANNOTATION_FLOAT.search(_code_sans_prose(exemple_annotation))
    assert _ANNOTATION_FLOAT.search(_code_sans_prose(exemple_retour))
    assert _LITTERAL_FLOTTANT.search(_code_sans_prose(exemple_litteral_nu))
    assert _LITTERAL_FLOTTANT.search(_code_sans_prose(exemple_decimal_piege))
    assert _LITTERAL_FLOTTANT.search(_code_sans_prose(exemple_exposant))
    assert not _APPEL_FLOAT.search(_code_sans_prose(exemple_prose))
    assert not _ANNOTATION_FLOAT.search(_code_sans_prose(exemple_prose))
    assert not _LITTERAL_FLOTTANT.search(_code_sans_prose(exemple_prose))
