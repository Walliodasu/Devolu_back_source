# ADR-007 — L'option du conjoint survivant est une entrée, jamais une supposition

- **Statut** : Retenue — dans le schéma de R1 dès la phase P4.
- **Décision associée** : `D7` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

En présence d'enfants tous communs, l'article 757 du Code civil ouvre au conjoint survivant une option entre le quart de la succession en pleine propriété et la totalité en usufruit. Cette option relève d'un choix personnel du conjoint, juridiquement engageant : ni le moteur ni un agent LLM ne peuvent la deviner sans produire un résultat fictif présenté comme certain.

## Décision

Le schéma d'entrée porte un champ explicite `option_conjoint: Literal["quart_pp", "usufruit_total", "non_exercee"]`. Si `non_exercee`, R1 ne choisit pas arbitrairement : il retourne les deux branches de dévolution chiffrées séparément.

## Conséquences

La NFR « aveu d'ignorance » (jamais d'approximation silencieuse) s'applique ici de façon concrète, et le résultat — deux dévolutions comparées côte à côte — est aussi un bon écran produit plutôt qu'une limitation à cacher. Décision engageante : elle fixe la forme de sortie de R1 (`Devolution` peut porter une liste de variantes, pas un unique résultat, dans ce cas précis).
