# ADR-010 — Les règles d'arrondi sont des données du référentiel, pas du code

- **Statut** : Retenue — dans `referentiel/arrondis.yaml` dès la phase P3.
- **Décision associée** : `D10` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

L'arrondi appliqué aux droits de mutation à titre gratuit et à l'assiette taxable est lui-même une règle fiscale datée, pas une convention technique universelle. La coder en dur (par exemple un `round()` fixe dans un résolveur) empêcherait de documenter sa base légale et de la faire évoluer sans toucher au code du domaine.

## Décision

Une règle d'arrondi est un type de donnée du référentiel — `RegleArrondi {portee, unite, mode}` — définie dans `referentiel/arrondis.yaml` et lue via le port `ReferentielReader`, au même titre qu'un abattement ou un barème.

## Conséquences

Le point d'arrondi est unique dans le domaine et changer sa règle est un diff YAML, jamais un patch de code. Décision réversible : la portée du type peut s'étendre sans casser les appelants existants.
