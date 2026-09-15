# ADR-015 — L'article 788 III bis du CGI (abattement bel-enfant) n'est pas retenu comme étant en vigueur

- **Statut** : Retenue avec réserve — **`confiance : moyenne`**, à confirmer par une lecture
  humaine directe de Légifrance (voir « Ce qui manque » plus bas) avant tout usage hors POC
- **Décision associée** : point ouvert (d) de `.claude/TODO.md`, L1 — c'est l'exemple d'ouverture
  du cahier des charges lui-même
- **Date** : 2026-09-15

## Contexte

Le cahier des charges construit tout son argumentaire d'ouverture sur cet exemple précis : deux
sources spécialisées se contredisent sur l'existence de l'article 788 III bis du CGI (abattement
de 15 932 € pour les enfants du conjoint ou du partenaire de PACS, contre 1 594 € auparavant), et
affirme que « la vérification sur le texte promulgué tranche : la mesure existe ». La note finale
du document (annexe B) demande cependant explicitement de revérifier ce point sur Légifrance avant
toute implémentation, et précise que le document s'appuie sur des sources secondaires dont l'une
au moins se contredit avec les autres.

Cette vérification a été faite cette session. **Son résultat contredit la conclusion du cahier des
charges.**

## Ce qui a été vérifié, et dans quel ordre

1. **Le texte consolidé de l'article 788 sur Légifrance**, interrogé via deux identifiants
   `LEGIARTI` distincts (`LEGIARTI000042194220` et `LEGIARTI000048499974`) : les deux affichent la
   même version, « en vigueur depuis le 1er août 2020 », modifiée par la loi n° 2020-935 du 30
   juillet 2020, sans date de fin de vigueur. Aucun paragraphe III bis n'y figure ; le paragraphe
   IV (abattement résiduel de 1 594 €) est présenté comme s'appliquant « à défaut d'autre
   abattement ».
2. **Deux mirroirs indépendants du même texte** (Doctrine.fr et vLex), interrogés séparément :
   tous deux confirment la version du 1er août 2020, sans paragraphe III bis.
3. **Le texte intégral de la loi n° 2026-103 du 19 février 2026** (loi de finances pour 2026,
   promulguée), recherché pour toute disposition modifiant l'article 788 ou créant un abattement
   pour les beaux-enfants : **aucune disposition de cette nature n'y a été trouvée**.
4. **La page BOFiP consolidée** sur les abattements successoraux ne mentionne aucun régime
   spécifique pour les beaux-enfants.
5. **La fiche de l'amendement gouvernemental n° I-3924** (projet de loi de finances 2026, sur le
   site de l'Assemblée nationale) montre en revanche que cet amendement — qui insère précisément
   un article 788 III bis, 15 932 €, conditions de prise en charge continue (5 ans pendant la
   minorité ou 10 ans cumulés) — a été **adopté en première lecture à l'Assemblée nationale le 3
   novembre 2025**.
6. La recherche fait également apparaître que **la commission mixte paritaire sur le projet de
   loi de finances 2026 a échoué** (« non conclusive »), ce qui, dans la procédure budgétaire
   française, conduit fréquemment à ce que des dispositions adoptées en première lecture ne soient
   pas reprises dans le texte finalement promulgué.
7. Plusieurs sources secondaires se contredisent explicitement entre elles sur l'issue finale —
   exactement la situation que décrit le cahier des charges. L'une d'elles (`hagnere-patrimoine.fr`,
   mise à jour du 10 mai 2026) affirme spécifiquement que l'amendement n'a **pas** été retenu dans
   le texte définitif, et attribue la confusion répandue à un mélange avec l'article 21 de la même
   loi (sans rapport, relatif à la Nouvelle-Calédonie).

## Décision

**L'article 788 III bis n'est pas traité comme étant en vigueur au millésime retenu
(2026-09-15).** L'amendement a été adopté en première lecture mais tout indique qu'il n'a pas
survécu au reste de la navette parlementaire (échec de la commission mixte paritaire). Le poids
des sources vérifiées ici penche du côté de la non-adoption : le texte consolidé de Légifrance
(vérifié par deux identifiants et deux miroirs indépendants) et le texte intégral de la loi
promulguée elle-même sont les deux sources les plus proches de l'autorité, et aucune des deux ne
porte trace de la mesure.

**Conséquence pour le jeu de référence** : le cas 12 (bel-enfant) est calculé sur la base du droit
commun — abattement résiduel de 1 594 € (art. 788, IV), taxé à 60 % dès le premier euro (art. 777,
Tableau III, non-parents) — et non sur l'hypothèse des 15 932 €. Voir
`eval/cases/12-bel-enfant.md` pour le calcul complet et pour le calcul comparatif « si l'article
existait », qui reste une donnée utile pour la démonstration du produit (UC-06 du cahier des
charges met justement en scène cette question).

## Ce qui manque pour passer de « confiance moyenne » à « vérifié »

Cette vérification a été conduite par récupération automatisée de pages web (recherche et lecture
de pages), pas par une lecture humaine directe d'un navigateur exécutant Légifrance. Deux limites
methodologiques à connaître avant de faire de ce point un argument public sans réserve :

- Légifrance est un site fortement dépendant de JavaScript ; une page récupérée sans exécution de
  script peut, dans certains cas, ne pas refléter fidèlement le rendu final vu par un utilisateur.
  La cohérence obtenue sur quatre sources indépendantes (Légifrance ×2, Doctrine.fr, vLex) réduit
  fortement ce risque sans l'annuler complètement.
- Le texte intégral de la loi n° 2026-103 est long ; une recherche automatisée peut manquer un
  article isolé au milieu de plusieurs centaines de dispositions, même si l'absence a été
  recherchée explicitement.

**Avant de citer ce résultat publiquement** (le README du projet, une démonstration en entretien,
UC-06), il est recommandé d'ouvrir soi-même `legifrance.gouv.fr/codes/article_lc/LEGIARTI000048499974`
dans un navigateur et de confirmer visuellement l'absence du paragraphe III bis, plus une recherche
manuelle du texte de la loi n° 2026-103 (recherche du mot « beaux-enfants » ou « 788 » sur le PDF du
Journal officiel). Le cas 12 reste marqué `statut: "a_verifier"` dans `eval/cases/12-bel-enfant.json`
tant que cette confirmation humaine n'a pas eu lieu, conformément à la méthode retenue en réponse à
la question Q2 (`.claude/TODO.md`) : **un cas dont la vérification n'est pas certaine ne compte pas
dans le score `poe eval` avant confirmation.**

## Pourquoi ce résultat renforce le projet plutôt qu'il ne le dessert

Que la conclusion retenue ici confirme ou contredise le récit d'ouverture du cahier des charges ne
change rien à la démonstration technique visée : dans les deux cas, la thèse du projet — qu'il
faut vérifier sur le texte promulgué plutôt que faire confiance à ce qui circule, et que l'écart
entre les deux réponses se chiffre en milliers d'euros (8 602,80 € sur le cas 12, du même ordre que
les « plus de 8 500 € » cités par le cahier des charges) — sort intacte. Le README documentera
cette contradiction et sa résolution telles quelles, y compris le fait qu'elle diverge de la
version racontée dans le cahier des charges d'origine : c'est la meilleure preuve possible que la
méthode de vérification du projet fonctionne indépendamment de ce qu'on voudrait qu'elle trouve.
