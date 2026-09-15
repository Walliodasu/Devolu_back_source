# Cas 06 — donation de 80 000 € il y a 16 ans

**Ce qu'il teste** : le non-rappel au-delà de quinze ans — la reconstitution complète de
l'abattement. C'est le levier d'optimisation de la transmission française (CDC, « le piège
temporel »), et le symétrique exact du cas 05.

## Situation

Identique au cas 05, à un seul paramètre près : la donation de 80 000 € date du 15/09/2010, soit
**16 ans** avant le décès — au-delà de la fenêtre des quinze ans de l'art. 784 du CGI.

## Calcul

**0. Masse civile** (C. civ. art. 922, réunion fictive ; ADR-013) — *correction apportée après la
vérification indépendante de la phase P1.* La réunion fictive de l'art. 922 n'a, à la différence
du rappel fiscal de l'art. 784, **aucune limite de quinze ans** : la donation de 2010 y est
réintégrée exactement comme au cas 05, alors même qu'elle est fiscalement « oubliée » ci-dessous.

```
masse civile = actif net (300 000) + donation réunie fictivement (80 000) = 380 000 €
```

**C'est le même montant qu'au cas 05** — la masse civile ne dépend pas du délai de quinze ans.
Sans conséquence sur les droits calculés plus bas : Alice, enfant unique, n'a ici aucune réserve à
faire valoir contre un autre héritier.

**Assiette fiscale du cas** (`attendu.assiette_fiscale`) — *corrigée pendant l'implémentation de
R3, comme au cas 05 : elle vaut, comme la masse civile, un total avant abattement individuel,
mais bornée par la fenêtre de quinze ans de l'art. 784 plutôt que sans limite* :

```
assiette fiscale = actif net (300 000) + donation rappelable, < 15 ans (0, hors fenêtre) = 300 000 €
```

Elle diverge ici de la masse civile (380 000 €) précisément parce que la donation, âgée de plus de
quinze ans, sort de la fenêtre du rappel fiscal sans sortir de la réunion fictive de l'art. 922 —
c'est exactement ce que ce cas est censé démontrer : la masse civile ne dépend pas du délai de
quinze ans, l'assiette fiscale en dépend entièrement.

**1. Part successorale d'Alice** (enfant unique) = 300 000 €.

**2. Traitement de la donation** — au-delà de quinze ans, la donation est **oubliée** pour le calcul
fiscal (CGI art. 784) : elle ne consomme ni l'abattement, ni aucune tranche du barème. L'abattement
se reconstitue intégralement.

```
abattement disponible = 100 000 €  (aucune consommation)
```

**3. Droits** (CGI art. 779, I ; art. 777, Tableau I) :

```
part taxable = 300 000 − 100 000 = 200 000 €

0      →  8 072 €  × 5 %  =    403,60 €
8 072  → 12 109 €  × 10 % =    403,70 €
12 109 → 15 932 €  × 15 % =    573,45 €
15 932 → 200 000 € × 20 % = 36 813,60 €
                             ─────────
                             38 194,35 €
```

**Total des droits** = **38 194,35 €**.

## Vérification croisée

```
écart avec le cas 05 (même patrimoine, même donation, 4 ans de plus) = 54 194,35 − 38 194,35 = 16 000,00 €
```

Cet écart s'explique intégralement par les 80 000 € de la donation de 2014, taxés au taux marginal
de 20 % dans les deux cas (`80 000 × 20 % = 16 000 €`) — la vérification croisée du cas 05
s'applique donc symétriquement ici. Concrètement : **quatre années de plus entre la donation et le
décès valent 16 000 € sur ce patrimoine** — c'est exactement le type d'écart que « la quasi-totalité
des familles concernées ignore ou découvre trop tard » (CDC §1.1), et que ni un LLM généraliste ni
la plupart des simulateurs gratuits ne signalent.

Sources : CGI art. 784, 779, 777 (Tableau I) — vérifiés Légifrance le 15/09/2026.
