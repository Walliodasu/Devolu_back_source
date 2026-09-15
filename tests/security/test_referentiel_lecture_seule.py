"""Aucune clause d'écriture Cypher (`CREATE|MERGE|SET|DELETE|REMOVE`) ne doit être atteignable
depuis l'API — c'est le test qui prouve la promesse « rien n'est persisté » (NFR Confidentialité,
CDC §1.8), pas seulement une convention de nommage.

Distinct de `test_pas_de_cypher_hors_adapter.py` : celui-ci vérifie un **emplacement** (le Cypher
reste dans `adapters/neo4j/`), celui-ci vérifie un **verbe** — aucune clause d'écriture nulle part
dans `src/devolu/`, y compris à l'intérieur de `adapters/neo4j/` lui-même une fois qu'il existera,
puisque CLAUDE.md désigne `scripts/load_referentiel.py` comme le seul module du dépôt autorisé à
écrire dans Neo4j.
"""

from __future__ import annotations

import re
from pathlib import Path

RACINE_SRC = Path(__file__).parent.parent.parent / "src" / "devolu"

# ⚠️ Motif volontairement simple, vérifié sans faux positif sur le code actuel (aucune route API
# n'existe encore). Un risque connu et pas encore rencontré : une route HTTP DELETE (P5+) pourrait
# écrire "DELETE" en majuscules dans une chaîne de comparaison de méthode ou une liste CORS — si ce
# test échoue un jour pour cette raison, resserrer le motif (ex. exiger un contexte Cypher, comme
# `DELETE\s+\w+\b` suivi d'un identifiant de nœud), pas le supprimer.
_CLAUSES_ECRITURE = re.compile(r"\b(CREATE|MERGE|SET|DELETE|REMOVE)\b")


def test_aucune_clause_decriture_cypher_dans_src() -> None:
    fautifs: list[str] = []
    for fichier in RACINE_SRC.rglob("*.py"):
        contenu = fichier.read_text(encoding="utf-8")
        if _CLAUSES_ECRITURE.search(contenu):
            fautifs.append(str(fichier))
    assert not fautifs, (
        "Clause d'écriture Cypher détectée dans src/devolu/ — seul "
        "scripts/load_referentiel.py est autorisé à écrire dans Neo4j :\n" + "\n".join(fautifs)
    )


def test_le_detecteur_lui_meme_fonctionne() -> None:
    """Garde-fou : si le motif régressait, ce test échouerait avant que le premier ne devienne
    inutile en silence."""
    assert _CLAUSES_ECRITURE.search("MERGE (n:Regle {code: $code}) SET n.montant = $montant")
    assert not _CLAUSES_ECRITURE.search("MATCH (n:Regle) RETURN n")
