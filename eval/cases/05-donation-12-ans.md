# Cas 05 — donation de 80 000 € il y a 12 ans

**Ce qu'il teste** : le rappel fiscal des quinze ans (CGI art. 784), et précisément le point
tranché à l'ADR-012 — le rappel joue sur l'abattement **et** sur la progressivité du barème, pas
seulement sur l'abattement. C'est le cas où un LLM généraliste et la plupart des simulateurs
échouent, selon le cahier des charges.

## Situation

Paul décède le 15/09/2026, veuf, un seul enfant, Alice. Paul lui avait donné 80 000 € le
15/09/2014 — soit 12 ans avant le décès, donc dans la fenêtre des quinze ans (CGI art. 784) : cette
donation est **rappelable**. Bien propre unique au décès, 300 000 €, aucune dette.

Le barème et les abattements sont identiques entre 2014 et 2026 (gelés depuis 2011-2012, voir CDC
§5 risque R2) : la donation de 2014 était donc soumise au même abattement de 100 000 € et au même
barème qu'aujourd'hui — hypothèse nécessaire pour recalculer les droits « déjà dus » à l'époque.

## Calcul

**0. Masse civile** (C. civ. art. 922, réunion fictive ; ADR-013) — *correction apportée après la
vérification indépendante de la phase P1, qui a relevé que ce champ oubliait la réunion fictive.*
Contrairement au rappel fiscal de l'art. 784 (limité à quinze ans), la réunion fictive de l'art.
922 pour le calcul de la réserve et de la quotité disponible n'a **aucune limite de temps** : la
donation de 2014 y est réintégrée, que le rappel fiscal s'applique ou non.

```
masse civile = actif net (300 000) + donation réunie fictivement (80 000) = 380 000 €
```

Sans conséquence sur les droits calculés plus bas : Alice, enfant unique, n'a ici aucune réserve
à faire valoir contre un autre héritier — ce champ reste purement informatif dans ce cas précis.

**Assiette fiscale du cas** (`attendu.assiette_fiscale`, distincte de l'assiette *individuelle*
d'Alice ci-dessous) — *corrigée pendant l'implémentation de R3 : la première version de ce champ
(280 000 €) confondait par erreur l'assiette cumulée d'un héritier particulier (calculée après son
propre abattement, étape 3 ci-dessous) avec l'assiette fiscale du cas dans son ensemble.* Par
construction, ce champ doit suivre la même logique que la masse civile ci-dessus — un total
**avant** application des abattements individuels — mais borné par la fenêtre de quinze ans de
l'art. 784, au lieu d'être sans limite comme l'art. 922 :

```
assiette fiscale = actif net (300 000) + donation rappelable, < 15 ans (80 000) = 380 000 €
```

Elle vaut ici exactement la masse civile, parce que l'unique donation du cas est rappelable ; le
cas 06 (donation non rappelable) montre le cas où les deux divergent.

**1. Part successorale d'Alice** (enfant unique) = 300 000 €.

**2. Abattement résiduel** (CGI art. 784, alinéa sur les abattements ; ADR-012) :

```
abattement résiduel = 100 000 − 80 000 (donation rappelée) = 20 000 €
```

**3. Méthode du rappel fiscal complet** (ADR-012 : le texte de l'art. 784 traite les biens
antérieurement transmis comme « inclus dans les tranches les plus élevées » — la nouvelle
transmission est taxée comme si elle s'empilait sur la donation, pas depuis la tranche à 5 %) :

```
assiette cumulée = donation (80 000) + part actuelle (300 000) − abattement théorique (100 000) = 280 000 €

Droits sur l'assiette cumulée (barème complet, depuis zéro) :
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 280 000 € × 20 % = 52 813,60 €
                               ─────────
                               54 194,35 €
```

**4. Crédit pour les droits déjà dus sur la donation seule**, recalculés au même abattement et au
même barème (pour éviter une double imposition des mêmes euros) :

```
assiette de la donation seule = 80 000 − 100 000 = −20 000 € → 0 € (entièrement absorbée par l'abattement à l'époque)
droits déjà dus = 0 €
```

**5. Droits dus aujourd'hui** = 54 194,35 − 0 = **54 194,35 €**.

## Vérification croisée

Le résultat se recoupe indépendamment avec le cas 06 (même situation, donation non rappelable) :
l'écart entre les deux (54 194,35 − 38 194,35 = 16 000,00 €) doit être exactement égal aux 80 000 €
de la donation, taxés au taux marginal de 20 % applicable aux deux cas (`80 000 × 20 % = 16 000 €`)
— ce qui se vérifie exactement, et confirme que la méthode ne comporte pas d'erreur
d'arithmétique.

Sources : CGI art. 784, 779, 777 (Tableau I) — vérifiés Légifrance le 15/09/2026 ; ADR-012 pour le
détail du raisonnement sur la double consommation (abattement + tranches).
