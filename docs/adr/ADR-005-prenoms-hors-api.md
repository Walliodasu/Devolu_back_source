# ADR-005 — Aucun prénom ne quitte le navigateur

- **Statut** : Retenue — appliquée au schéma `SimulationRequest` dès la phase P5.
- **Décision associée** : `D5` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le cahier des charges (§1.6) promet qu'aucune donnée n'apparaît dans un prompt envoyé au LLM, tout en plaçant l'état complet du cas (`case: FamilyGraph`, qui inclurait les alias saisis par l'utilisateur) dans un checkpoint Redis pendant deux heures — la promesse et l'architecture ne coïncidaient pas exactement. Par ailleurs, le POC utilise le palier gratuit de l'API Gemini, dont les conditions prévoient une réutilisation possible des contenus soumis : avec un prénom réel dans le prompt, ce palier deviendrait inapproprié même pour un usage de démonstration.

## Décision

L'API ne connaît jamais de prénom : chaque personne du cas est identifiée par une référence opaque (`p1`, `p2`…). La table `ref → prénom`, si l'utilisateur choisit d'en saisir, vit exclusivement côté front (`SignalStore` Angular) et n'est jamais envoyée au backend. Le schéma d'entrée de l'API (`SimulationRequest`) rejette explicitement tout champ `alias` ou `prenom` (`extra="forbid"`).

## Conséquences

« Aucune donnée dans les prompts » devient vrai par construction, pas par discipline : un agent LLM ne peut recevoir que des références, des montants et des codes d'article, quel que soit le prompt écrit. Le checkpoint Redis est anonyme sans traitement supplémentaire. Le test automatisé exigé par le cahier des charges se réduit à une validation de schéma (un `alias` envoyé est refusé en 422), plutôt qu'à un test qui inspecterait le contenu réel d'un prompt. Décision engageante : c'est un contrat d'API, à respecter dès la première intégration du front.
