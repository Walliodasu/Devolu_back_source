"""Harnais d'évaluation — exécute le jeu de référence et produit un rapport Markdown.

Pas encore implémenté : les 9 cas du POC et leur schéma (`eval/schema.py`, `eval/cases/*.json`)
arrivent à la phase P1 (`.claude/TODO.md`). Ce stub existe pour que la tâche `poe eval` ait une
cible stable dès maintenant, et pour que la CI puisse déjà référencer le job sans qu'il soit vert.
"""

from __future__ import annotations

import sys


def main() -> None:
    print(
        "poe eval : pas encore implémenté "
        "(arrive phase P1 — le jeu de référence n'existe pas encore).",
        file=sys.stderr,
    )
    raise SystemExit(1)


if __name__ == "__main__":
    main()
