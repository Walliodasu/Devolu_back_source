"""Chargement du référentiel YAML vers Neo4j — idempotent (décision D3).

Pas encore implémenté : le référentiel lui-même (`referentiel/*.yaml`) et l'adaptateur Neo4j
arrivent respectivement aux phases P3 et P5 (`.claude/TODO.md`). Ce stub existe pour que la tâche
`poe load-referentiel` ait une cible stable dès maintenant.
"""

from __future__ import annotations

import sys


def main() -> None:
    print(
        "poe load-referentiel : pas encore implémenté (arrive phase P5).",
        file=sys.stderr,
    )
    raise SystemExit(1)


if __name__ == "__main__":
    main()
