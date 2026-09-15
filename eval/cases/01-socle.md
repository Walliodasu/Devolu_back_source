# Cas 01 — socle

**Ce qu'il teste** : liquidation du régime matrimonial (communauté réduite aux acquêts) et
abattements de base. C'est l'oracle de calibration du jeu de référence — personne ne devrait s'y
tromper, y compris les simulateurs gratuits en ligne.

## Situation

Paul décède le 15/09/2026. Il était marié à Claire sous le régime de la communauté réduite aux
acquêts. Le couple a deux enfants communs, Alice et Bruno, tous deux vivants. Le patrimoine du
couple se résume à un bien commun (le logement) valant 1 000 000 €. Aucune dette, aucun bien
propre. Claire exerce l'option du conjoint survivant en faveur du quart en pleine propriété
(art. 757 C. civ., choix possible puisque les deux enfants sont communs).

## Calcul

**1. Liquidation du régime matrimonial** (C. civ. art. 1401 ; C. civ. art. 922 pour la masse de
réserve, sans donation ici) — la moitié du bien commun appartient déjà à Claire et sort de la
succession :

```
masse successorale = 1 000 000 € / 2 = 500 000 €
```

**2. Réserve et quotité disponible** (C. civ. art. 913, deux enfants) : réserve = 2/3 de la masse
civile = 333 333,33 € ; quotité disponible = 1/3 = 166 666,67 €. Purement informatif ici : aucune
donation ni testament ne vient la réduire, la dévolution légale la respecte automatiquement.

**3. Dévolution** (C. civ. art. 757, option quart_pp) :

```
Claire = 500 000 € × 1/4 = 125 000 €   (exonérée, CGI art. 796-0 bis)
reste  = 375 000 €
Alice = Bruno = 375 000 € / 2 = 187 500 € chacun
```

**4. Droits par enfant** (CGI art. 779, I : abattement 100 000 € ; art. 777, Tableau I) :

```
part taxable = 187 500 − 100 000 = 87 500 €

0      →  8 072 €  × 5 %  =    403,60 €
8 072  → 12 109 €  × 10 % =    403,70 €
12 109 → 15 932 €  × 15 % =    573,45 €
15 932 → 87 500 €  × 20 % = 14 313,60 €
                              ─────────
                              15 694,35 €  par enfant
```

**Total des droits** : 15 694,35 € × 2 = **31 388,70 €**.

**Abattement résiduel** (`attendu.droits_par_heritier[].abattement_residuel`) — *corrigé pendant
l'implémentation de R3 : la première version de ce champ (0 pour Alice et Bruno) confondait
l'abattement théorique disponible pour cette transmission avec ce qu'il resterait après une
consommation qui n'a ici aucun sens (la succession clôt la relation, il n'y a pas de transmission
suivante à concurrencer).* Convention retenue, vérifiée par cohérence croisée avec les cas 05/06 :
`abattement_residuel` est l'abattement théorique **net des seules donations déjà rappelées**
(art. 784) — jamais net de la transmission en cours elle-même. En l'absence de toute donation
antérieure (comme ici), il vaut donc l'abattement théorique en entier, 100 000 €, que la part
transmise le dépasse ou non. Cette convention est celle du cas 06 (donation existante mais hors
fenêtre de 15 ans, abattement reconstitué à 100 000 €) et du cas 12 (abattement résiduel = 1 594 €,
son plein montant, bien que le legs le dépasse largement) : les trois cas doivent rester cohérents
entre eux.

## Vérification

Cas simple, vérifiable directement contre n'importe quel simulateur gratuit en ligne concordant
sur le cas canonique (méthode retenue pour les cas 01-05, voir `.claude/TODO.md`, Q2).
Sources : Code civil art. 757, 913, 922, 1401 ; CGI art. 777 (Tableau I), 779 — tous vérifiés sur
Légifrance le 15/09/2026 (voir `docs/referentiel-articles.md`).
