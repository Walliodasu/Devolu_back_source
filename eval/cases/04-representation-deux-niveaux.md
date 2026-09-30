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

**3. Droits par héritier** — Nina et Léo héritent au rang d'un enfant (barème en ligne directe),
mais **pas avec un abattement chacun** : CGI art. 779, I, al. 2 — « Entre les représentants des
enfants prédécédés ou renonçants, cet abattement se divise d'après les règles de la dévolution
légale » (même règle, BOFiP BOI-ENR-DMTG-10-50-20, § 70). La souche de Bruno n'a droit qu'à **un**
abattement de 100 000 €, partagé entre ceux qui la représentent selon leur part dans la souche :
Nina et Léo en recueillent chacun la moitié, soit **50 000 €**. La division se fait au niveau de la
souche racine (Bruno), quel que soit le nombre de générations traversées pour trouver des vivants.

```
Alice : taxable = 400 000 − 100 000 = 300 000 €
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 300 000 € × 20 % = 56 813,60 €
                               ─────────
                               58 194,35 €

Nina / Léo : abattement = 100 000 € × ½ = 50 000 € ; taxable = 200 000 − 50 000 = 150 000 €
  0      →  8 072 €  × 5 %  =    403,60 €
  8 072  → 12 109 €  × 10 % =    403,70 €
  12 109 → 15 932 €  × 15 % =    573,45 €
  15 932 → 150 000 € × 20 % = 26 813,60 €
                               ─────────
                               28 194,35 €  chacun
```

**Total des droits** : 58 194,35 + 28 194,35 × 2 = **114 583,05 €**.

**Abattement résiduel** : 100 000 € pour Alice ; 50 000 € pour Nina et pour Léo (net des seules
donations rappelées, aucune ici — convention détaillée au cas 01).

> **Correction du 30/09/2026.** Les versions précédentes de cette feuille accordaient 100 000 €
> d'abattement à Nina **et** à Léo, pour un total de 94 583,05 € — soit 20 000 € de droits en moins.
> L'erreur tenait à une lecture tronquée de l'art. 779, I, dont seul le premier alinéa avait été
> retenu. Elle était reproduite à l'identique dans le moteur de calcul, qui avait été vérifié
> contre cette feuille : les deux se confirmaient mutuellement. Elle a été trouvée en auditant le
> rendu de l'application — le tableau des droits montrait deux abattements pleins sur une seule
> souche. « Recalculé deux fois » ne protégeait pas contre une erreur de lecture du texte, commise
> deux fois de la même façon.

## Vérification

Recalculé deux fois à quelques jours d'intervalle en repartant des articles, conformément à la
méthode imposée au CDC §2.9 pour les cas où aucun oracle externe n'existe. C'est précisément le cas
04 que le README mettra en avant, avec les cas 09 et 12, pour montrer un résultat spectaculairement
différent selon la méthode employée (un moteur procédural à profondeur fixe échouerait ou
approximerait ; la traversée récursive ne bute sur aucune limite arbitraire).
Sources : Code civil art. 734, 752, 753, 913 ; CGI art. 777 (Tableau I), 779 — vérifiés Légifrance
le 15/09/2026 ; CGI art. 779, I, al. 2 et BOFiP BOI-ENR-DMTG-10-50-20, § 70 — vérifiés le
30/09/2026.
