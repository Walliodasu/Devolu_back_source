# Cas 03 — représentation, une souche

**Ce qu'il teste** : la représentation successorale (C. civ. art. 751-753) — le mécanisme qui donne
son nom au projet. C'est le premier cas où les simulateurs gratuits échouent typiquement, faute de
gérer un enfant prédécédé.

## Situation

Paul décède le 15/09/2026, veuf (pas de conjoint survivant). Il a eu trois enfants : Alice et Chloé,
vivantes, et Bruno, prédécédé, qui laisse deux enfants (Léa et Tom, petits-enfants de Paul). Bien
propre unique, 900 000 €, aucune dette.

## Calcul

**1. Masse successorale** — pas de communauté à liquider (veuf) :

```
masse successorale = 900 000 €
```

**2. Dévolution avec représentation** (C. civ. art. 734, ordre des descendants ; art. 751-753,
représentation) : trois enfants au premier degré (Alice, Chloé, Bruno) forment trois souches. Bruno
étant prédécédé, ses deux enfants le représentent et se partagent sa part par tête (art. 753, alinéa
2 : « dans une souche… la division se fait par tête »).

```
Alice  = 900 000 € / 3 = 300 000 €
Chloé  = 900 000 € / 3 = 300 000 €
souche Bruno = 900 000 € / 3 = 300 000 €  →  Léa = Tom = 300 000 € / 2 = 150 000 € chacun
```

Vérification de l'invariant (CDC §2.9, exactitude de la dévolution) :
`300 000 + 300 000 + 150 000 + 150 000 = 900 000 €` ✓.

**3. Droits par héritier** — Léa et Tom héritent **au même titre qu'un enfant** (par
représentation, art. 779, I s'applique à « la part de chacun des enfants vivants ou
**représentés** ») : même abattement de 100 000 € chacun, pas une fraction de celui de Bruno.

```
Alice / Chloé : taxable = 300 000 − 100 000 = 200 000 €
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 200 000 € × 20 % = 36 813,60 €
                               ─────────
                               38 194,35 €  chacune

Léa / Tom : taxable = 150 000 − 100 000 = 50 000 €
  0      →  8 072 €  × 5 %  =   403,60 €
  8 072  → 12 109 €  × 10 % =   403,70 €
  12 109 → 15 932 €  × 15 % =   573,45 €
  15 932 → 50 000 €  × 20 % = 6 813,60 €
                              ────────
                              8 194,35 €  chacun
```

**Total des droits** : 38 194,35 × 2 + 8 194,35 × 2 = **92 777,40 €**.

**Abattement résiduel** : 100 000 € pour chacun des quatre héritiers, y compris Léa et Tom par
représentation (convention détaillée au cas 01 — net des seules donations rappelées, aucune ici).

## Vérification

Cas de complexité intermédiaire : vérifié par calcul manuel article par article (la représentation
n'est en général pas gérée par les simulateurs gratuits, qui ne servent donc pas d'oracle ici — cf.
méthode retenue au CDC §2.9, point 2 : vérification contre le texte plutôt que contre un
simulateur). Sources : Code civil art. 734, 751, 752, 753, 913 ; CGI art. 777 (Tableau I), 779 —
vérifiés Légifrance le 15/09/2026.
