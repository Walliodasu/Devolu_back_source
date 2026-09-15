# ADR-009 — Bitemporalité dans le modèle dès la phase P3, un seul axe exposé en v1

- **Statut** : Retenue — dans `domain/values.Bitemporel` et `domain/referentiel/` dès la phase P3.
- **Décision associée** : `D9` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le risque R2 du cahier des charges (« instabilité du droit ») anticipe qu'une réforme des droits de mutation à titre gratuit peut intervenir à tout moment. Sans bitemporalité, rejouer une simulation d'hier à l'identique après une réforme du référentiel devient impossible — le résultat changerait silencieusement selon la date d'exécution plutôt que selon la date demandée.

## Décision

Chaque donnée du référentiel porte deux axes temporels : `valid_from`/`valid_to` (la période où la règle s'applique en droit) et `recorded_at` (le moment où le référentiel l'a connue). L'API n'expose que le premier axe via le paramètre `as_of` en v1 ; l'en-tête `X-Known-As-Of`, qui exploiterait le second, reste défini dans le modèle mais optionnel côté contrat.

## Conséquences

Rejouer un cas passé reste possible dès le premier jour du référentiel, sans réécriture de schéma le jour où une réforme survient. Décision réversible côté API (exposer `X-Known-As-Of` plus tard ne casse rien), mais engageante côté données : retirer un des deux axes après coup demanderait de retoucher tous les modèles du référentiel.
