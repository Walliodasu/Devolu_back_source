# ADR-011 — Deux dépôts séparés, contrat OpenAPI comme seule interface

- **Statut** : Retenue — la tâche `poe openapi` existe dès la phase P0 (stub) et devient effective en P5.
- **Décision associée** : `D11` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

`Devolu_back_source` et `Devolu_front_source` sont deux dépôts Git distincts, avec des remotes GitHub séparés, créés indépendamment avant le début de ce plan. Aucun mono-repo n'est envisagé.

## Décision

Aucun code n'est partagé entre les deux dépôts. Le contrat entre backend et frontend est exclusivement le schéma OpenAPI, exporté par `poe openapi` et publié comme artefact de la CI backend ; le front le consomme via `openapi-typescript` pour générer son client.

## Conséquences

Toute rupture de contrat est visible comme un diff du fichier `openapi.json` en CI, jamais découverte au runtime côté front. Décision réversible en théorie (un futur mono-repo resterait possible), mais son coût de retour en arrière croît avec chaque phase ajoutée à l'un ou l'autre dépôt.
