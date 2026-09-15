# ADR-008 — Élicitation et agent adverse : détection déterministe, LLM seulement pour formuler

- **Statut** : Retenue — dans `agents/nodes/` à la phase P6.
- **Décision associée** : `D8` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le cahier des charges (§2.6) marque les agents `elicitor` et `adversary` comme consommant un LLM pour décider *quelle* question poser. Or la NFR « aucune question dont la réponse ne change aucun montant » n'est vérifiable que si la décision d'émettre une question est elle-même déterministe et rattachable à un calcul précis — un LLM qui choisit librement les questions ne peut pas être testé sur ce critère autrement qu'empiriquement, cas par cas.

## Décision

Un `MissingFact` n'est émis que par un résolveur (R1, R2 ou R3) qui a effectivement atteint une règle réclamant un fait absent, jamais par une liste rédigée a priori. Le LLM n'intervient que pour formuler la question en langage naturel à partir du `MissingFact` ; la détection elle-même — y compris pour l'agent adverse (donation non déclarée, contrat d'assurance-vie ignoré, régime matrimonial absent…) — reste un ensemble de vérifications Python déterministes.

## Conséquences

La NFR « aucune question inutile » devient testable directement : pour chaque question émise, rejouer le calcul avec deux valeurs plausibles du fait manquant doit changer le résultat, sinon le test échoue. C'est un écart assumé par rapport au cahier des charges (qui marque ces agents « LLM : Oui » pour la décision elle-même), documenté comme tel dans le README. Décision réversible : elle ne touche que l'implémentation des nœuds `elicitor` et `adversary`, pas leur contrat d'interface.
