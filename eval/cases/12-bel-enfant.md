# Cas 12 — bel-enfant élevé depuis ses 8 ans

> **⚠️ Statut : `a_verifier`.** Ce cas est l'exemple d'ouverture du cahier des charges lui-même —
> celui qui illustre pourquoi le projet existe. Sa réponse dépend entièrement d'un point de droit
> que deux sources spécialisées se contredisent, et que la vérification menée en session
> (ADR-015) ne tranche qu'avec une **confiance moyenne**, faute d'une lecture humaine directe de
> Légifrance dans un navigateur. Ce cas ne compte pas dans le score `poe eval` tant que cette
> confirmation n'a pas eu lieu.

**Ce qu'il teste** : les conditions d'application de l'abattement du bel-enfant (art. 788 III bis
allégué) — et, plus largement, la capacité du produit à dire « je ne sais pas avec certitude »
plutôt que d'affirmer un chiffre faux avec assurance. C'est le troisième cas de démonstration
retenu (avec 04 et 09), et le plus important pour la thèse du projet.

## Situation

Paul décède le 15/09/2026, marié à Claire sous le régime de la séparation de biens. Claire a un
fils d'une précédente union, Théo, aujourd'hui âgé de 24 ans, que Paul a élevé de ses 8 ans à ses
24 ans — seize années de prise en charge continue, sans jamais l'avoir adopté. Paul lui a légué
50 000 € par testament (Théo n'a aucun lien de filiation légale ou adoptive avec Paul : il n'est
**pas héritier ab intestat**, sa vocation vient uniquement du legs).

## Ce qui a été vérifié (voir ADR-015 pour le détail complet)

Le cahier des charges affirme, en ouverture, que la vérification sur le texte promulgué tranche en
faveur de l'existence de l'article 788 III bis (15 932 € d'abattement, conditions de durée
remplies ici : 16 ans > 10 ans cumulés minorité + majorité). La vérification menée cette session
sur Légifrance — texte consolidé de l'article 788 (deux identifiants distincts), deux miroirs
indépendants (Doctrine.fr, vLex), et texte intégral de la loi n° 2026-103 du 19 février 2026 —
**ne trouve aucune trace de ce paragraphe**. Un amendement gouvernemental créant précisément cette
mesure a bien été adopté en première lecture à l'Assemblée nationale (3 novembre 2025), mais la
commission mixte paritaire sur ce texte a échoué, et tout indique que la mesure n'a pas survécu au
reste de la navette parlementaire.

**Ce document présente donc les deux calculs**, celui retenu par défaut et sa variante
hypothétique, pour que le cas reste utile quelle que soit l'issue de la vérification humaine
demandée par l'ADR-015.

## Calcul retenu (article 788 III bis non en vigueur)

À défaut de tout autre abattement applicable, Théo relève de l'abattement résiduel de l'art. 788,
IV (1 594 €), et du taux applicable aux non-parents dès le premier euro taxable (art. 777, Tableau
III : 60 %).

```
legs           = 50 000 €
abattement      =  1 594 €  (CGI art. 788, IV)
part taxable    = 48 406 €

droits = 48 406 € × 60 % = 29 043,60 €
```

## Calcul hypothétique (si l'article 788 III bis était en vigueur)

```
legs           = 50 000 €
abattement      = 15 932 €  (CGI art. 788 III bis, allégué)
part taxable    = 34 068 €

droits = 34 068 € × 60 % = 20 440,80 €
```

## L'écart, et pourquoi il est la démonstration du projet

```
écart = 29 043,60 − 20 440,80 = 8 602,80 €
```

Cet écart — plus de 8 600 € sur un simple legs de 50 000 € — est du même ordre de grandeur que les
« plus de 8 500 € » que le cahier des charges cite pour son propre exemple d'ouverture (sur une
succession de 200 000 €). Que la conclusion retenue ici se confirme ou s'inverse après lecture
humaine, la démonstration reste la même : un LLM entraîné sur un web qui se contredit donnera
l'une ou l'autre réponse avec le même aplomb, et l'écart se chiffre en milliers d'euros. C'est
précisément ce que ce produit doit éviter de faire — y compris en assumant ici, explicitement,
qu'il ne peut pas encore garantir sa propre réponse à 100 % sur ce point précis (voir le champ
`statut: "a_verifier"` du fichier JSON).

Sources : ADR-015 (raisonnement complet) ; CGI art. 788 (IV), 777 (Tableau III) — vérifiés
Légifrance le 15/09/2026.
