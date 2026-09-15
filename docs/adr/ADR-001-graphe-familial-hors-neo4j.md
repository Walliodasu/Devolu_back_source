# ADR-001 — Le graphe familial ne touche jamais Neo4j

- **Statut** : Retenue — socle du domaine dès la phase P2.
- **Décision associée** : `D1` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le cahier des charges (§2.4) propose de projeter le graphe familial en mémoire via `CALL apoc.graph.fromData`, puis d'exécuter une traversée `MATCH` de longueur variable (`-[:ENFANT_DE*1..6]-`) pour résoudre la représentation. Or `apoc.graph.fromData` produit un graphe **virtuel** : un objet retourné, non indexé, non interrogeable par `MATCH`. Un chemin de longueur variable exige des nœuds réellement écrits dans la base. Les deux seules sorties sont donc : écrire le graphe familial dans Neo4j puis le supprimer après chaque requête (ce qui contredit frontalement la promesse « le serveur ne stocke rien », ouvre un risque de fuite inter-requêtes et de concurrence), ou faire la traversée en Python pur.

## Décision

La traversée du graphe familial (souches, représentation, degrés, ordres) est implémentée en Python pur, sur une structure immuable (`FamilyGraph`), dans `domain/case/traversals.py`. Neo4j ne reçoit jamais le graphe d'un cas utilisateur.

## Conséquences

La promesse « rien n'est persisté » devient vraie par construction et testable : aucune clause d'écriture Cypher n'existe dans le dépôt hors du chargeur de référentiel (`scripts/load_referentiel.py`). Les résolveurs R1 à R3 deviennent testables sans aucune base — condition nécessaire pour un jeu de référence exécuté en CI hors ligne. La latence p95 (< 1,5 s) cesse d'être un sujet : un arbre familial de 5 à 30 nœuds se parcourt en microsecondes en mémoire, contre plusieurs millisecondes par aller-retour réseau vers Neo4j. La thèse « graphe » du cahier des charges n'est pas abandonnée : Neo4j sert la traçabilité (`Regle → ArticleLoi → Citation`), le sous-graphe de preuve (UC-04) et la requête inverse d'impact — pas l'arithmétique. C'est une décision engageante : elle définit le squelette du domaine ; l'abandonner impliquerait de réécrire l'ensemble des résolveurs.
