# Cas 02 — séparation de biens

**Ce qu'il teste** : l'effet du régime matrimonial sur la masse successorale — exactement le point
que, selon le cahier des charges, « beaucoup de simulateurs gratuits sautent, [se trompant] d'un
facteur deux ».

## Situation

Identique au cas 01 (Paul, Claire, Alice, Bruno, 1 000 000 € de patrimoine, option quart_pp), à une
seule différence : Paul et Claire sont mariés sous le régime de la **séparation de biens**
(C. civ. art. 1536). Le bien de 1 000 000 € est donc un bien **propre** de Paul, pas un bien commun.

## Calcul

**1. Liquidation du régime matrimonial** — sous la séparation de biens, il n'y a pas de masse
commune à liquider : aucune moitié ne sort au profit de Claire avant l'ouverture de la succession.

```
masse successorale = 1 000 000 €   (contre 500 000 € au cas 01 — même patrimoine total, régime différent)
```

**2. Dévolution** (C. civ. art. 757, option quart_pp) :

```
Claire = 1 000 000 € × 1/4 = 250 000 €   (exonérée)
reste  = 750 000 €
Alice = Bruno = 750 000 € / 2 = 375 000 € chacun
```

**3. Droits par enfant** :

```
part taxable = 375 000 − 100 000 = 275 000 €

0      →  8 072 €  × 5 %  =     403,60 €
8 072  → 12 109 €  × 10 % =     403,70 €
12 109 → 15 932 €  × 15 % =     573,45 €
15 932 → 275 000 € × 20 % =  51 813,60 €
                               ──────────
                               53 194,35 €  par enfant
```

**Total des droits** : 53 194,35 € × 2 = **106 388,70 €**.

**Abattement résiduel** : 100 000 € pour Alice et Bruno (convention détaillée au cas 01 — net des
seules donations rappelées, aucune ici, jamais net de la transmission en cours).

## Vérification et comparaison

```
écart avec le cas 01 (même patrimoine total, régime différent) = 106 388,70 − 31 388,70 = 75 000,00 €
```

Cet écart de 75 000 € sur un patrimoine total identique est **exactement** la démonstration visée
par le cahier des charges : ignorer la liquidation du régime matrimonial revient à transmettre deux
fois plus que ce qui devrait l'être, et l'erreur se chiffre ici à plusieurs dizaines de milliers
d'euros. Vérifié contre simulateur gratuit (méthode cas 01-05), avec vigilance particulière sur le
paramétrage du régime matrimonial — un champ que plusieurs simulateurs gratuits n'exposent
simplement pas, ce qui revient à appliquer silencieusement la communauté par défaut.
Sources : Code civil art. 757, 913, 1536 ; CGI art. 777 (Tableau I), 779 — vérifiés Légifrance le
15/09/2026.
