# ADR-013 — La masse civile de la réserve (art. 922) réunit fictivement toutes les donations, sans limite de quinze ans

- **Statut** : Retenue — vérifiée sur Légifrance, phase P1 (2026-09-15)
- **Décision associée** : point ouvert (b) de `.claude/TODO.md`, L1 ; précise **D6**
- **Date** : 2026-09-15

## Contexte

**D6** (voir ADR-006) tranche que la masse civile (fondement de la réserve et de la quotité
disponible) et l'assiette fiscale (fondement des droits) sont deux objets distincts, sans dire
précisément comment la première se calcule. Le cahier des charges ne détaille pas non plus cette
mécanique. Il fallait vérifier le texte de l'article 922 du Code civil pour la fixer précisément,
avant d'écrire R1 et R2 (phase P4).

## Décision

L'article 922 du Code civil, vérifié sur Légifrance, dispose que la masse de calcul de la réserve
et de la quotité disponible s'obtient en réunissant **fictivement** à l'actif net du défunt **la
valeur de toutes les donations antérieures qu'il a consenties, sans limite de quinze ans** —
contrairement au rappel fiscal de l'article 784 du CGI (ADR-012), qui lui est borné à quinze ans.
Ces deux fenêtres temporelles sont donc réellement différentes, pas seulement les périmètres et
les dates de valorisation déjà actées par D6 : une donation de vingt ans n'est plus rappelée
fiscalement (elle ne consomme plus d'abattement, ADR-012), mais elle continue à peser sur le
calcul de la réserve pendant toute la vie du donateur.

Le texte précise aussi la règle de valorisation, différente de celle du calcul fiscal : les biens
donnés sont réunis « d'après leur état à l'époque de la donation et leur valeur à l'ouverture de
la succession » — c'est-à-dire que l'on retient l'état physique du bien au moment de la donation
(pas ses améliorations ultérieures faites par le donataire) mais sa valeur vénale au jour du
décès.

## Conséquences

R1 (dévolution, qui calcule réserve et quotité disponible) et R2 (liquidation, qui produit la
`MasseCivile`) doivent tous deux avoir accès à l'historique complet des donations, sans le filtrer
sur quinze ans — ce filtre n'appartient qu'au calcul fiscal de R3. Concrètement, le modèle de
données ne doit jamais associer une seule date de péremption aux donations : la fenêtre de quinze
ans est une propriété du calcul fiscal (R3), pas une propriété de la donation elle-même. Aucun des
9 cas du POC ne fait usage de cette distinction en pratique (aucun cas ne combine une donation
ancienne avec un patrimoine qui excède la quotité disponible), mais la modéliser correctement dès
P4 évite une reprise ultérieure quand l'extension au périmètre complet ajoutera un cas qui
l'exerce réellement.
