# ADR-004 — Les quotes-parts civiles sont des fractions exactes

- **Statut** : Retenue — dans `domain/values.py` dès la phase P2.
- **Décision associée** : `D4` (voir `.claude/TODO.md`, §2)
- **Date** : 2026-09-15

## Contexte

Un invariant central de la dévolution (CDC UC-02) est que la somme des quotes-parts attribuées vaut exactement 1. Or une répartition par souche produit naturellement des tiers, sixièmes, etc. (ex. une succession en trois souches, l'une représentée par deux petits-enfants : 1/3, 1/3, 1/6, 1/6). Représentée en `Decimal`, cette somme est sujette à des écarts d'arrondi — l'invariant devient faux pour des raisons purement techniques, et un tel écart serait un bug silencieux au cœur du produit.

## Décision

Les quotes-parts civiles (dévolution, réserve, quotité disponible) sont typées `fractions.Fraction`, exactes par construction. `Decimal` n'apparaît qu'au moment de convertir une quote-part en un montant en euros, sous le contrôle explicite d'une règle d'arrondi du référentiel (voir ADR-010).

## Conséquences

L'invariant « la somme des quotes-parts vaut 1 » est vérifiable exactement, y compris par test `hypothesis` sur des arbres familiaux générés aléatoirement, sans tolérance d'erreur à choisir arbitrairement. Décision engageante : elle est dans la signature de retour de R1, R2 et de tous les schémas d'API qui exposent une quote-part — la changer après coup demanderait de retoucher l'ensemble du contrat de sortie du domaine.
