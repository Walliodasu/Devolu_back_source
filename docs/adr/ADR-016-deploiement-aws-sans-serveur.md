# ADR-016 — Production sur AWS, sans serveur allumé en permanence

- **Statut** : Retenue, en production depuis le 2026-12-26. Le choix de CloudFormation est remplacé par Terraform (ADR-017).
- **Date** : 2026-12-26

## Contexte

Le projet tournait uniquement en local. La production doit être sur AWS, avec un front et un backend indépendants, le modèle de langage dans Amazon Bedrock, et un coût proche de zéro quand personne n'utilise le site. Deux promesses contraignent les choix : le serveur ne stocke aucun cas, et un état de conversation vit deux heures.

## Décision

| Besoin | Retenu | Écarté, et pourquoi |
|---|---|---|
| Backend en conteneur | Lambda (image Docker, Lambda Web Adapter) derrière une adresse de fonction | App Runner : fermé aux nouveaux clients. ECS Express Mode : ne descend pas à zéro, répartiteur de charge facturé en continu |
| Front | S3 privé et CloudFront | Un conteneur : l'application Angular n'est faite que de fichiers statiques, rien à exécuter |
| État de conversation | DynamoDB à la demande | ElastiCache : facturé en continu, et exige un réseau privé |
| Modèle de langage | Bedrock, Amazon Nova 2 Lite, profil d'inférence `eu.` | Claude Haiku 5.5, premier choix : refusé à ce compte par AWS (403). Sonnet 5.6 et Opus 5.6 : pas de profil limité à l'Union européenne |
| Secrets | Rôles IAM ; Secrets Manager branché, non créé par défaut | Une clé d'API Bedrock dans un secret : un secret de plus à protéger, là où un rôle n'en crée aucun |
| Infrastructure décrite en code | CloudFormation, remplacé depuis (ADR-017) | Terraform : un état à héberger et à verrouiller, sans bénéfice à cette échelle |
| Droits de la CI | OIDC GitHub, un rôle par dépôt, branche `prod` seulement | Des clés d'accès AWS dans les secrets GitHub : permanentes, donc volables |

CloudFront sert le site et l'API sous une seule adresse : pas de CORS, et l'adresse de la fonction refuse tout appel qui ne vient pas de lui.

Neo4j n'est pas déployé. Le calcul n'en dépend pas (ADR-002).

## Conséquences

- Local et production diffèrent par le stockage des conversations (Redis, DynamoDB). `tests/unit/test_aws.py` déroule la même conversation sur DynamoDB et en mémoire, et exige un résultat identique.
- **DynamoDB n'efface pas à l'heure dite.** Une ligne expirée est supprimée en arrière-plan, parfois quelques jours plus tard. Le backend refuse de relire un état de plus de deux heures, mais la donnée anonyme peut rester physiquement présente un peu plus longtemps. Les sauvegardes de la table sont désactivées.
- Première requête après une période calme : environ 4 secondes de démarrage à froid (mesuré dans l'émulateur Lambda).
- Le navigateur doit joindre l'empreinte SHA-256 de chaque corps de requête, exigée par la signature de CloudFront vers Lambda (`core/api/empreinte-corps.ts` côté front).
- Tout appel public peut déclencher un appel Bedrock, donc un coût. Un plafond de dépense dans le compte AWS est obligatoire avant de passer au plan payant.
