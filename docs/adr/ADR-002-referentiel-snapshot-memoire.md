# ADR-002 — Le référentiel est chargé une fois en snapshot immuable

- **Statut** : Retenue — snapshot dès la phase P3 ; Neo4j ajouté en P5 comme seconde implémentation du même port.
- **Décision associée** : `D2` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

`POST /v1/simulation` vise moins de 1,5 s au 95e percentile (NFR Latence), et `POST /v1/scenarios` (R4) relance les résolveurs R1 à R3 sur chaque variante explorée — potentiellement des dizaines par appel. Avec un aller-retour Neo4j par lecture du référentiel (abattement, barème, quotité d'usufruit…), la cible de latence est inatteignable dès qu'un scénario mobilise plus de quelques lectures. Le référentiel du POC ne dépasse pourtant pas ~60 articles : il tient intégralement en mémoire.

## Décision

Le référentiel est chargé une fois au démarrage du processus dans un `ReferentielSnapshot` immuable, indexé par date d'effet (`as_of`). Toute lecture passe par le port `ReferentielReader` (`ports/referentiel.py`), dont `adapters/memory/snapshot.py` est l'implémentation de référence, utilisée du début du projet jusqu'à la phase P5.

## Conséquences

Le domaine (résolveurs R1 à R4) se développe et se teste sans qu'aucune base ne tourne. Neo4j devient la source d'autorité et la surface d'exploration publique (sous-graphe de preuve, explorateur UC-08), jamais le chemin chaud du calcul. Décision engageante mais isolée : elle vit entièrement derrière le port, et la seconde implémentation (`adapters/neo4j/`, phase P5) est validée par la même suite de tests de contrat que le snapshot mémoire.
