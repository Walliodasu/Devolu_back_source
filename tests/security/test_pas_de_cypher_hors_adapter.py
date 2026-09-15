"""Aucune clause Cypher (`MATCH`, `MERGE`, `CREATE`) ne doit apparaître hors de `adapters/neo4j/`
et `scripts/` — voir CLAUDE.md, « Ne pas faire ».

Aucun code Cypher n'existe encore dans le dépôt (l'adaptateur Neo4j arrive en phase P5, décision
Q4) : ce test passe aujourd'hui trivialement, et c'est voulu — il établit le garde-fou avant que
P5 n'ait la moindre occasion de l'enfreindre, plutôt que d'attendre que le code existe pour
découvrir après coup qu'aucun test ne le surveillait.
"""

from __future__ import annotations

import re
from pathlib import Path

RACINE_SRC = Path(__file__).parent.parent.parent / "src" / "devolu"
RACINE_SCRIPTS = Path(__file__).parent.parent.parent / "scripts"

# Emplacements autorisés à contenir du Cypher (chemins relatifs à src/devolu, ou scripts/ entier).
_EMPLACEMENTS_AUTORISES = (RACINE_SRC / "adapters" / "neo4j",)

_MOTS_CLES_CYPHER = re.compile(r"\b(MATCH|MERGE|CREATE)\b")


def _fichiers_python_hors_emplacements_autorises() -> list[Path]:
    fichiers = []
    for fichier in RACINE_SRC.rglob("*.py"):
        if any(
            emplacement in fichier.parents or fichier.parent == emplacement
            for emplacement in _EMPLACEMENTS_AUTORISES
        ):
            continue
        fichiers.append(fichier)
    return fichiers


def test_aucun_mot_cle_cypher_hors_adapter_neo4j() -> None:
    fautifs: list[str] = []
    for fichier in _fichiers_python_hors_emplacements_autorises():
        contenu = fichier.read_text(encoding="utf-8")
        if _MOTS_CLES_CYPHER.search(contenu):
            fautifs.append(str(fichier))
    assert not fautifs, "Cypher détecté hors de adapters/neo4j/ :\n" + "\n".join(fautifs)


def test_scripts_load_referentiel_est_le_seul_endroit_de_scripts_avec_du_cypher() -> None:
    """`scripts/load_referentiel.py` est le seul module du dépôt autorisé à écrire dans Neo4j
    (voir CLAUDE.md) ; les autres scripts ne devraient contenir aucun Cypher."""
    if not RACINE_SCRIPTS.exists():
        return
    fautifs: list[str] = []
    for fichier in RACINE_SCRIPTS.rglob("*.py"):
        if fichier.name == "load_referentiel.py":
            continue
        contenu = fichier.read_text(encoding="utf-8")
        if _MOTS_CLES_CYPHER.search(contenu):
            fautifs.append(str(fichier))
    assert not fautifs, "Cypher détecté hors de load_referentiel.py dans scripts/ :\n" + "\n".join(
        fautifs
    )
