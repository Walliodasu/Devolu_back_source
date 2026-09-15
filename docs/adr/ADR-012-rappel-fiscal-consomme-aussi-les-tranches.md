# ADR-012 — Le rappel fiscal des quinze ans consomme aussi les tranches du barème, pas seulement l'abattement

- **Statut** : Retenue — vérifiée sur Légifrance, phase P1 (2026-09-15)
- **Décision associée** : point ouvert (a) de `.claude/TODO.md`, L1
- **Date** : 2026-09-15

## Contexte

Le cahier des charges (§1, « le piège temporel ») et la requête Cypher illustrative de son §2.4 ne
modélisent le rappel fiscal de l'article 784 du CGI qu'à travers la consommation de l'abattement :
une donation antérieure réduit l'abattement disponible du bénéficiaire, point final. C'est une
simplification répandue dans la vulgarisation, mais elle n'est pas complète : elle ignore l'effet
du rappel sur la **progressivité** du barème.

## Décision

Le texte de l'article 784 du CGI, vérifié sur Légifrance cette session, dispose que les donations
antérieures rappelables sont, pour le calcul des droits dus sur la nouvelle transmission,
« considérées comme inclus dans les tranches les plus élevées » de l'assiette taxable. Le rappel
fiscal porte donc sur deux choses à la fois :

1. **L'abattement** : le montant déjà donné, dans la limite de l'abattement théorique, réduit
   l'abattement encore disponible aujourd'hui.
2. **Les tranches du barème** : la nouvelle transmission est taxée comme si elle venait
   s'empiler au-dessus de la donation antérieure dans le barème progressif — elle ne repart pas de
   la tranche à 5 %.

La méthode de calcul retenue (voir `eval/cases/05-donation-12-ans.md` pour son application
complète) : le total (donations rappelables + transmission actuelle − abattement théorique total)
est taxé selon le barème complet depuis zéro ; on en soustrait les droits qui auraient été
théoriquement dus sur la seule donation antérieure, calculés avec le même abattement et le même
barème. La différence est le montant dû aujourd'hui. C'est la méthode notariale usuelle et elle
respecte exactement le texte de l'article 784.

## Conséquences

Le résolveur fiscal (R3, phase P4) doit implémenter cette méthode à deux opérations, pas la
version simplifiée « abattement seul ». L'écart entre les deux méthodes est loin d'être
négligeable : sur le cas 05 du jeu de référence (donation de 80 000 € rappelée, succession de
300 000 €), la méthode complète donne 54 194,35 € de droits contre un résultat très inférieur si
seul l'abattement était affecté. C'est exactement le type d'erreur que le risque R1 du cahier des
charges (« erreur de modélisation juridique ») désigne comme critique, et qu'un LLM généraliste
ou un simulateur qui applique la version simplifiée commettrait silencieusement.
