# ADR-017 — Infrastructure en Terraform, dans un dépôt dédié

- **Statut** : Retenue. Remplace le choix de CloudFormation fait dans ADR-016.
- **Date** : 2026-12-26

## Contexte

La production a démarré avec trois piles CloudFormation, écrites dans les dépôts applicatifs. Chaque push sur `prod` livrait à la fois du code et de l'infrastructure. Les rôles de déploiement devaient donc pouvoir créer et supprimer des services, bien plus que ce que demande la livraison d'une image ou de quelques fichiers.

Terraform est par ailleurs l'outil le plus demandé dans les équipes, y compris hors d'AWS, et celui que l'auteur du projet doit maîtriser.

## Décision

| Besoin | Retenu | Écarté, et pourquoi |
|---|---|---|
| Outil | Terraform | CloudFormation : fonctionne, mais propre à AWS |
| Emplacement du code | Un dépôt dédié et privé, `Devolu_infra` | Dans chaque dépôt applicatif : le front et le back partagent des services, et leurs déploiements gardaient des droits trop larges |
| État de Terraform | Bucket S3 privé et versionné, verrou natif | Dans Git : l'état peut contenir des secrets en clair |
| Identités et droits | Un module à part (`socle`), appliqué à la main | Appliqués par la CI : elle pourrait s'accorder tous les droits |
| Passage à Terraform | Reprise des ressources existantes (`import`) | Recréation : coupure du site et nouvelle adresse publique |

Les dépôts applicatifs ne livrent plus que du code : une image pour le back, des fichiers pour le front.

## Conséquences

- Une variable d'environnement, la mémoire ou le modèle Bedrock se changent dans `Devolu_infra`, sans redéployer le code. Si une nouvelle version du code en dépend, l'infrastructure passe d'abord.
- Terraform ignore l'image en service (`ignore_changes`), sinon il remettrait l'ancienne à chaque application.
- CloudFormation annulait seul une mise à jour ratée, pas Terraform. Le workflow de déploiement du back remet donc lui-même l'ancienne image si la nouvelle ne répond pas.
- L'état devient un fichier à protéger. Le bucket garde 90 jours d'anciennes versions.
