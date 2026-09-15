# ADR-003 — Le YAML versionné est la source de vérité du référentiel

- **Statut** : Retenue — le YAML est écrit à la phase P1/P3, avant toute ligne de Cypher.
- **Décision associée** : `D3` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le référentiel juridique (~60 articles pour le POC) doit être relisible et vérifiable par un tiers non développeur — la mitigation retenue au risque R1 (« erreur de modélisation juridique ») du cahier des charges. Un référentiel saisi directement en base (via une console Neo4j ou un script de seed impératif) n'est ni diffable en revue de PR, ni relisible sans outillage spécifique.

## Décision

`referentiel/*.yaml` est la source de vérité, versionnée dans le dépôt. Neo4j en est une projection reconstructible : `scripts/load_referentiel.py` (le seul module du dépôt autorisé à écrire dans Neo4j) reconstruit le graphe de zéro depuis le YAML, de façon idempotente (`MERGE` sur le code de chaque nœud).

## Conséquences

Le référentiel devient un livrable en soi, relisible par un étudiant en notariat ou un CGP sans toucher au code. Toute correction de règle est un diff de quelques lignes YAML, jamais une migration de base. Décision engageante : elle définit le sens de toutes les écritures du projet — Neo4j ne fait jamais autorité, il reflète toujours l'état du YAML au dernier chargement.
