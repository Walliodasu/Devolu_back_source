"""Export du schéma OpenAPI — publié en artefact CI et consommé par le front (décision D11).

Pas encore implémenté : les routes de calcul arrivent à la phase P5 (`.claude/TODO.md`). Ce stub
existe pour que la tâche `poe openapi` ait une cible stable dès maintenant.
"""

from __future__ import annotations

import sys


def main() -> None:
    print(
        "poe openapi : pas encore implémenté (arrive phase P5, quand l'API de calcul existe).",
        file=sys.stderr,
    )
    raise SystemExit(1)


if __name__ == "__main__":
    main()
