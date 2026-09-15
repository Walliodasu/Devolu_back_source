# ADR-014 — Le barème de l'usufruit (art. 669) s'exprime en âge révolu

- **Statut** : Retenue — vérifiée sur Légifrance, phase P1 (2026-09-15)
- **Décision associée** : point ouvert (c) de `.claude/TODO.md`, L1
- **Date** : 2026-09-15

## Contexte

Le cahier des charges reproduit le barème de l'article 669 du CGI avec des bornes en âge
(« jusqu'à 20 ans », « 21 à 30 ans »…) sans préciser la sémantique exacte de la borne : un
usufruitier qui fête son 61ᵉ anniversaire le jour même du fait générateur bascule-t-il ce jour-là
dans la tranche suivante, ou seulement le lendemain ? La question a un effet direct et non
négligeable sur la valeur (10 points de pourcentage d'écart entre deux tranches adjacentes).

## Décision

Le texte de l'article 669, vérifié sur Légifrance (deux identifiants `LEGIARTI` distincts,
concordants), utilise explicitement l'expression **« ans révolus »** pour chaque borne : « moins
de 21 ans révolus », « moins de 31 ans révolus », etc. Un âge est *révolu* le jour de
l'anniversaire lui-même (on a 61 ans révolus le jour de son 61ᵉ anniversaire, pas la veille). Par
conséquent, une personne qui fête son 61ᵉ anniversaire reste dans la tranche « moins de 61 ans
révolus » (51 à 60 ans) jusqu'à la veille de ce jour, et **bascule dans la tranche suivante le
jour même de son 61ᵉ anniversaire**. La fonction de barème (`domain/values.age_revolu`, puis
`quotite_usufruit`, phase P2/P3) doit calculer l'âge en années entières atteintes à la date
`as_of`, sans marge, et comparer avec des bornes strictement inférieures (`age_revolu < 61` pour
rester dans la tranche 51-60).

## Conséquences

Le test unitaire dédié (`tests/unit/test_bareme_usufruit.py`, phase P3) doit couvrir explicitement
les neuf bornes du barème (20/21, 30/31 … 90/91 ans), avec un cas au jour exact de l'anniversaire
et un cas la veille, pour chacune — pas seulement des âges pris au hasard dans chaque tranche.
C'est un point de vigilance qui a valeur d'exemple pour toute autre règle datée du référentiel : la
NFR de fraîcheur et de citation ne sert à rien si la sémantique d'une borne est mal interprétée en
silence.
