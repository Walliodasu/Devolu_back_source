"""Harnais d'évaluation — exécute le jeu de référence et produit un rapport Markdown.

Le jeu de référence lui-même existe depuis la phase P1 (`eval/schema.py`, `eval/cases/*.json`,
9 cas, voir `docs/referentiel-articles.md` et `docs/adr/ADR-012` à `ADR-015` pour leur
vérification). Ce qui manque encore, c'est un `moteur` à exécuter : les résolveurs R1 à R3
arrivent à la phase P4 (`.claude/TODO.md`). Ce stub garde `poe eval` câblé à une cible stable en
attendant, plutôt que de laisser la tâche pointer vers un module inexistant.
"""

from __future__ import annotations

import sys

from eval.schema import CasEval


def charger_cas() -> list[CasEval]:
    """Déjà utilisable dès P1 : charge et valide les 9 cas (voir `tests/eval/test_schema.py`)."""
    from pathlib import Path

    racine = Path(__file__).parent / "cases"
    return [
        CasEval.model_validate_json(p.read_text(encoding="utf-8"))
        for p in sorted(racine.glob("*.json"))
    ]


def main() -> None:
    cas = charger_cas()
    print(
        f"poe eval : {len(cas)} cas chargés et valides, mais aucun `moteur` à exécuter "
        "(les résolveurs R1 à R3 arrivent phase P4 — .claude/TODO.md).",
        file=sys.stderr,
    )
    raise SystemExit(1)


if __name__ == "__main__":
    main()
