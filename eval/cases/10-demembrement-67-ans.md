# Cas 10 — bien démembré, usufruitier tiers de 67 ans

**Ce qu'il teste** : le barème de l'usufruit de l'article 669 du CGI, et la notion d'« âge révolu »
tranchée à l'ADR-014.

## Situation

Paul décède le 15/09/2026, un seul enfant, Alice. Paul détenait la **nue-propriété** d'un bien
valant 200 000 € en pleine propriété ; l'usufruit en est détenu par un tiers encore vivant, Marie,
âgée de 67 ans à la date du décès. (Situation typique : Paul avait reçu la nue-propriété de ce bien
par une donation antérieure de ses propres parents, qui s'en étaient réservé l'usufruit — Marie
étant, par exemple, la mère de Paul, encore vivante.) Aucun autre bien.

C'est le cas où le **défunt** transmet une nue-propriété qu'il détenait déjà — à distinguer du cas
où le défunt aurait été lui-même usufruitier : dans cette dernière situation, l'usufruit
s'éteindrait à son décès sans aucun droit (le nu-propriétaire récupère la pleine propriété
automatiquement, CDC « Sur quoi on calcule »), et il n'y aurait rien à valoriser ici — ce n'est pas
le cas testé.

## Calcul

**1. Quotité de nue-propriété** (CGI art. 669, âge de l'usufruitier — ici Marie, pas le défunt) :
Marie a 67 ans **révolus** au jour du décès. D'après le barème (vérifié Légifrance, ADR-014,
bornes en « ans révolus »), la tranche « moins de 71 ans révolus » (61 à 70 ans) donne un usufruit
de 40 % et une nue-propriété de 60 %.

```
quotité nue-propriété (67 ans révolus) = 60 %
valeur de la nue-propriété = 200 000 € × 60 % = 120 000 €
```

**2. Cette valeur entre dans la succession de Paul** (c'est un bien réel qu'il possédait, pas une
fiction) : masse civile = assiette fiscale = 120 000 €, transmise en totalité à Alice, enfant
unique.

**3. Droits** (CGI art. 779, I ; art. 777, Tableau I) :

```
part taxable = 120 000 − 100 000 = 20 000 €

0      →  8 072 €  × 5 %  =  403,60 €
8 072  → 12 109 €  × 10 % =  403,70 €
12 109 → 15 932 €  × 15 % =  573,45 €
15 932 → 20 000 €  × 20 % =  813,60 €
                            ────────
                            2 194,35 €
```

**Total des droits** = **2 194,35 €**.

**Abattement résiduel** : 100 000 € pour Alice (convention détaillée au cas 01 — net des seules
donations rappelées, aucune ici ; sans lien avec la valorisation en nue-propriété ci-dessus).

## Vérification

Vérifiable contre les simulateurs gratuits qui exposent un champ de démembrement (une minorité
d'entre eux, d'où la précision requise sur la sémantique « ans révolus » — ADR-014). Point de
vigilance à part : la moitié des simulateurs les plus simples ignorent purement et simplement le
démembrement (CDC, annexe A, colonne « qui échoue » du cas 10) et taxeraient les 200 000 € de
pleine propriété, surestimant les droits d'un facteur 10 sur ce cas précis.
Sources : CGI art. 669, 779, 777 (Tableau I) — vérifiés Légifrance le 15/09/2026 ; ADR-014.
