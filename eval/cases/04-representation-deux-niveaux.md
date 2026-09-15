# Cas 04 — représentation à deux niveaux

**Ce qu'il teste** : la représentation sur une traversée de profondeur **non fixée à l'avance** —
le cas que le cahier des charges désigne comme celui « où tout le monde échoue sauf une traversée
[de graphe] », et l'un des trois cas de démonstration retenus (avec 09 et 12).

## Situation

Paul décède le 15/09/2026, veuf. Deux enfants : Alice (vivante) et Bruno (prédécédé). Bruno avait un
unique enfant, Tom, lui-même prédécédé avant Paul. Tom laisse deux enfants, Nina et Léo — les
arrière-petits-enfants de Paul. Bien propre unique, 800 000 €.

## Calcul

**1. Masse successorale** = 800 000 € (veuf, pas de communauté à liquider).

**2. Dévolution** (C. civ. art. 752, « la représentation a lieu à l'infini » en ligne directe
descendante ; art. 753, subdivision de souche) : deux souches au premier degré, Alice et Bruno.
Bruno prédécédé → son unique enfant Tom le représenterait, mais Tom est **lui-même prédécédé** :
c'est alors la **subdivision de la souche** qui s'applique (art. 753, alinéa 1) — les enfants de
Tom (Nina, Léo) représentent Tom, qui représentait Bruno. Toute la part de la souche Bruno leur
revient intégralement, répartie par tête entre eux puisqu'ils sont seuls dans leur sous-souche.

```
Alice        = 800 000 € / 2 = 400 000 €
souche Bruno = 800 000 € / 2 = 400 000 €  →  sous-souche Tom (subdivision) → Nina = Léo = 400 000 € / 2 = 200 000 € chacun
```

Invariant : `400 000 + 200 000 + 200 000 = 800 000 €` ✓. **C'est la traversée à profondeur
inconnue** que le cahier des charges cite explicitement (§2.4) : rien dans l'énoncé ne dit a priori
qu'il faut descendre deux niveaux plutôt qu'un seul — il faut simplement descendre jusqu'à trouver
des vivants, quel que soit le nombre de générations éteintes entre-temps.

**3. Droits par héritier** — Nina et Léo héritent au même titre qu'un enfant, abattement de
100 000 € chacun (art. 779, I) :

```
Alice : taxable = 400 000 − 100 000 = 300 000 €
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 300 000 € × 20 % = 56 813,60 €
                               ─────────
                               58 194,35 €

Nina / Léo : taxable = 200 000 − 100 000 = 100 000 €
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 100 000 € × 20 % = 16 813,60 €
                               ─────────
                               18 194,35 €  chacun
```

**Total des droits** : 58 194,35 + 18 194,35 × 2 = **94 583,05 €**.

**Abattement résiduel** : 100 000 € pour Alice, Nina et Léo, y compris par représentation à deux
niveaux (convention détaillée au cas 01 — net des seules donations rappelées, aucune ici).

## Vérification

Recalculé deux fois à quelques jours d'intervalle en repartant des articles, conformément à la
méthode imposée au CDC §2.9 pour les cas où aucun oracle externe n'existe. C'est précisément le cas
04 que le README mettra en avant, avec les cas 09 et 12, pour montrer un résultat spectaculairement
différent selon la méthode employée (un moteur procédural à profondeur fixe échouerait ou
approximerait ; la traversée récursive ne bute sur aucune limite arbitraire).
Sources : Code civil art. 734, 752, 753, 913 ; CGI art. 777 (Tableau I), 779 — vérifiés Légifrance
le 15/09/2026.
