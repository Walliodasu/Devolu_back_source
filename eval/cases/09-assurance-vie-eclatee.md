# Cas 09 — assurance-vie alimentée avant et après 70 ans

**Ce qu'il teste** : l'éclatement d'un **même contrat** entre les articles 990 I et 757 B du CGI
selon la date de chaque prime — « une source d'erreur massive, y compris chez les professionnels »
selon le cahier des charges, et l'un des trois cas de démonstration retenus (avec 04 et 12).

## Situation

Paul décède le 15/09/2026, un seul enfant, Alice. Paul avait souscrit un contrat d'assurance-vie
désignant Alice comme unique bénéficiaire, alimenté par deux primes :

- 250 000 € versés le 01/03/2021, à l'âge de 65 ans (**avant** 70 ans → régime de l'art. 990 I) ;
- 100 000 € versés le 01/03/2026, à l'âge de 75 ans (**après** 70 ans → régime de l'art. 757 B).

Aucun autre bien successoral dans ce cas (volontairement, pour isoler le mécanisme testé — voir la
note du fichier JSON sur le partage de l'abattement ligne directe dans un cas combiné).

## Calcul

**1. Isoler la fiscalité de l'assurance-vie de la masse civile** (décision D6 : le contrat « suit
sa propre chaîne », hors succession). `masse_civile = 0`, `assiette_fiscale = 0` : ce cas ne
comporte aucun actif successoral au sens civil.

**2. Prime versée avant 70 ans — art. 990 I** :

```
prime           = 250 000 €
abattement       = 152 500 €  (par bénéficiaire)
part taxable     =  97 500 €
```

`97 500 €` reste sous le seuil de 700 000 € : un seul taux s'applique.

```
prélèvement = 97 500 € × 20 % = 19 500,00 €
```

**3. Prime versée après 70 ans — art. 757 B** :

```
prime           = 100 000 €
abattement global = 30 500 €  (tous contrats du même assuré confondus, pas par bénéficiaire — à
                                la différence de l'art. 990 I)
part taxable     =  69 500 €
```

Cette part taxable rejoint le régime **successoral ordinaire** selon le lien de parenté (ici, ligne
directe) — ce n'est pas un prélèvement séparé comme pour l'art. 990 I. Alice n'a par ailleurs aucun
autre bien dans ce cas isolé : son abattement ligne directe de 100 000 € (art. 779, I) est donc
intact et absorbe entièrement les 69 500 € :

```
69 500 € < 100 000 € (abattement disponible) → droits sur cette fraction = 0 €
```

**Total des droits d'Alice** : 19 500,00 € (990 I) + 0 € (757 B) = **19 500,00 €**.

## Vérification

Le point de vérification central de ce cas n'est pas le montant lui-même mais **l'éclatement** :
un moteur (ou un professionnel) qui appliquerait un seul régime à la totalité du contrat se
tromperait systématiquement — soit en appliquant l'abattement de 152 500 € à la totalité des
350 000 € (sous-évaluant fortement les droits dus sur la fraction post-70 ans), soit en appliquant
l'abattement global de 30 500 € à la totalité (survalorisant les droits sur la fraction pré-70 ans).
Sources : CGI art. 990 I, 757 B — vérifiés Légifrance le 15/09/2026, avec vérification croisée de
la relation entre les deux textes (art. 990 I s'applique « lorsque [les sommes] n'entrent pas dans
le champ d'application de l'article 757 B » — c'est donc l'art. 757 B qui porte la condition d'âge).
