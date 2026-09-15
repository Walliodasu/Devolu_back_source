# Fiche des articles — vérification Légifrance, 15 septembre 2026

> Millésime retenu pour tout le jeu de référence du POC : **2026-09-15** (décision Q3,
> `.claude/TODO.md`). Chaque montant ci-dessous a été vérifié cette session contre Légifrance et,
> quand c'était nécessaire pour trancher une contradiction, contre le texte du Journal officiel et
> les travaux parlementaires — jamais repris tel quel du cahier des charges. Méthode : voir
> ADR-012 à ADR-015 pour les quatre points qui demandaient un arbitrage, ce document pour le
> reste, qui ne faisait pas débat.

## Code civil

| Article | Objet | Contenu vérifié |
|---|---|---|
| 734 | Ordres d'héritiers | 1° descendants ; 2° père et mère + collatéraux privilégiés (frères, sœurs, leurs descendants) ; 3° ascendants ordinaires ; 4° collatéraux ordinaires. Chaque ordre exclut les suivants. |
| 751 | Représentation | « Fiction qui a pour effet d'appeler les représentants aux droits du représenté. » |
| 752 | Représentation, ligne directe | A lieu à l'infini en ligne descendante directe — fonde le cas 04 (deux niveaux). |
| 752-1 | Représentation, ascendants | Exclue pour les ascendants ; le plus proche dans chaque ligne exclut le plus éloigné. |
| 752-2 | Représentation, collatéraux | Admise au profit des enfants et descendants des frères et sœurs du défunt. |
| 753 | Partage de la représentation | « La division s'opère par souche... s'il y a lieu, par subdivision de souche. Dans une souche..., la division se fait par tête. » — fonde exactement le calcul des cas 03 et 04. |
| 757 | Droits du conjoint survivant, enfants | Enfants tous communs : option entre l'usufruit de la totalité et le quart en pleine propriété. Un ou plusieurs enfants non communs : le quart en pleine propriété **sans option**. |
| 796-0 bis (CGI) | Exonération du conjoint | Le conjoint survivant et le partenaire de PACS sont totalement exonérés de droits de succession. |
| 913 | Quotité disponible, descendants | 1/2 avec un enfant, 1/3 avec deux enfants, 1/4 avec trois enfants ou plus — donc réserve = 1/2, 2/3, 3/4 respectivement (le complément). |
| 913-1 | Décompte des enfants | Les descendants de tout degré comptent pour l'enfant dont ils prennent la place (règle qui fait qu'une souche représentée compte pour une seule « tête » au sens de l'art. 913). |
| 914-1 | Quotité disponible, conjoint sans descendant | 3/4 en présence d'un conjoint survivant non divorcé, à défaut de descendant. |
| 922 | Masse de calcul de la réserve | Réunion **fictive** à l'actif net de **toutes** les donations antérieures consenties par le défunt (aucune limite de quinze ans — mécanisme purement civil, distinct du rappel fiscal de l'art. 784 CGI), « d'après leur état à l'époque de la donation et leur valeur à l'ouverture de la succession ». Fonde **D6** et l'ADR-013. |
| 1401 | Communauté légale, actif | La communauté se compose activement des acquêts faits par les deux époux, ensemble ou séparément, durant le mariage. |
| 1536 | Séparation de biens | Chaque époux conserve l'administration, la jouissance et la libre disposition de ses biens personnels ; aucune masse commune à liquider au décès. |

## Code général des impôts

| Article | Objet | Contenu vérifié |
|---|---|---|
| 669 | Barème de l'usufruit | Barème par tranche d'âge **révolu** de l'usufruitier (« moins de 61 ans révolus » = 51 à 60 ans compris ; le jour du 61ᵉ anniversaire, on reste dans la tranche « moins de 61 ans révolus » jusqu'à ce qu'elle soit elle-même dépassée). Valeurs vérifiées identiques à celles du cahier des charges, de 90 %/10 % à 10 %/90 %. Non modifié depuis 2003. |
| 777 | Tarif des droits, trois tableaux | **Tableau I** (ligne directe, et époux/PACS) : 5 % à 45 % en sept tranches, bornes vérifiées identiques au cahier des charges (8 072 / 12 109 / 15 932 / 552 324 / 902 838 / 1 805 677 €). **Tableau III** (collatéraux/non-parents) : frères et sœurs 35 % puis 45 % au-delà de 24 430 € ; parents jusqu'au 4ᵉ degré 55 % ; au-delà et non-parents 60 % dès le premier euro taxable. |
| 779 | Abattements | I. 100 000 € par part de chaque ascendant ou enfant vivant ou représenté. II. 159 325 € pour les personnes handicapées (abattement propre, qui s'ajoute à celui du lien de parenté — pas d'exclusion dans le texte). IV. 15 932 € entre frères et sœurs. V. 7 967 € entre neveux et nièces. |
| 784 | Rappel fiscal des quinze ans | Fenêtre de quinze ans. Point vérifié activement (voir ADR-012) : le texte prévoit que les donations antérieures rappelables sont « considérées comme inclus dans les tranches les plus élevées » — le rappel porte donc **à la fois** sur l'abattement et sur la progressivité du barème, pas seulement sur l'abattement. |
| 788, III | Abattement — dons aux organismes d'intérêt général | Sans objet pour le périmètre du POC (aucun des 9 cas). |
| 788, IV | Abattement résiduel | 1 594 €, « à défaut d'autre abattement ». S'applique au bel-enfant du cas 12, faute d'un article 788 III bis en vigueur — voir **ADR-015**. |
| 788, III bis | Abattement bel-enfant (allégué) | **N'existe pas dans le texte actuellement en vigueur**, malgré une large circulation médiatique contraire. Voir ADR-015 pour le détail de la vérification et les sources qui se contredisent. |
| 757 B | Assurance-vie, primes après 70 ans | Abattement de 30 500 €, **global par assuré**, tous contrats confondus (pas par bénéficiaire). Porte sur « la fraction des primes versées après l'âge de soixante-dix ans ». Le texte ne traite pas explicitement le sort des gains/produits ; la doctrine constante (BOFiP, confirmée par plusieurs sources professionnelles concordantes) les exonère. |
| 990 I | Assurance-vie, primes avant 70 ans | Abattement de 152 500 € **par bénéficiaire**. Prélèvement à 20 % jusqu'à 700 000 € de part taxable, 31,25 % au-delà. Le champ d'application est défini **négativement** : « lorsqu'elles n'entrent pas dans le champ d'application de l'article 757 B » — c'est donc 757 B qui porte la condition d'âge, pas 990 I. |

## Méthode de vérification

Pour chaque article : recherche du texte sur `legifrance.gouv.fr` (au moins deux identifiants
`LEGIARTI` distincts quand plusieurs existaient, pour écarter un lien mort ou une redirection
trompeuse), recoupement avec au moins une source secondaire indépendante (BOFiP, Doctrine.fr,
vLex, ou une publication professionnelle datée), et pour le point le plus contesté (l'article 788
III bis), recoupement avec le texte intégral du Journal officiel et avec la fiche de l'amendement
parlementaire lui-même. Le détail du raisonnement pour les quatre points qui ne faisaient pas
consensus entre les sources est dans les ADR 012 à 015, pas ici : ce document ne liste que ce qui
a été confirmé sans ambiguïté.
