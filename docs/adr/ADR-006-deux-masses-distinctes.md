# ADR-006 — Masse civile et assiette fiscale sont deux objets distincts, jamais fusionnés

- **Statut** : Retenue — à vérifier texte en main dès la phase P1, avant l'écriture de R2/R3 en P4.
- **Décision associée** : `D6` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Le cahier des charges (§2.5, résolveur R2) fait produire une unique `Masse` regroupant liquidation du régime matrimonial et calcul des droits. Or le droit distingue deux périmètres : la masse de calcul civile (article 922 du Code civil), qui sert à déterminer la réserve héréditaire et la quotité disponible — actif net plus donations rapportables réunies fictivement, valorisées **au jour du décès** — et l'assiette fiscale (article 784 du CGI), qui sert à calculer les droits — part taxable plus donations de moins de quinze ans, valorisées **au jour de la donation**. Les périmètres, les dates de valorisation et les fenêtres temporelles diffèrent ; les confondre fausserait silencieusement à la fois la réserve et les droits, en paraissant juste.

## Décision

R2 (liquidation) produit deux objets distincts : `MasseCivile` (fondement de la réserve et de la quotité disponible) et `AssietteFiscale` (fondement des droits). Ils ne sont jamais fusionnés en un type unique, y compris en sortie d'API.

## Conséquences

L'erreur de modélisation la plus probable du projet — repérée en lecture critique du cahier des charges avant toute ligne de code — est neutralisée dans le modèle de données lui-même plutôt que confiée à la vigilance de chaque calcul ultérieur. Décision engageante : elle structure le modèle de données de R2 et R3.
