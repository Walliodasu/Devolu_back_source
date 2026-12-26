# Dévolu sur AWS

Ce document explique où vit chaque partie du projet sur AWS, comment faire la première mise en
ligne, et comment la suite se déploie toute seule. Il suppose que vous débutez sur AWS. Les raisons
des choix sont dans [ADR-016](adr/ADR-016-deploiement-aws-sans-serveur.md) et
[ADR-017](adr/ADR-017-infrastructure-terraform-depot-dedie.md).

## Vue d'ensemble

```
                         navigateur
                             │  https://xxxx.cloudfront.net
                             ▼
                        CloudFront
              /, /cas, …  │       │  /v1/*, /readyz
                          ▼       ▼
        FRONT     S3 (fichiers)   Lambda (conteneur FastAPI)     BACK
                                  │              │
                                  ▼              ▼
                              DynamoDB        Bedrock
                         (conversations, 2 h) (Nova)  

  Livrer du code      push sur prod ──▶ GitHub Actions ──▶ ECR puis Lambda (back), S3 (front)
  Changer un service  dépôt Devolu_infra ──▶ GitHub Actions ──▶ Terraform
```

## Qui fait quoi

| Partie du projet | Service AWS | Équivalent Google Cloud | Ce qu'il fait ici |
|---|---|---|---|
| Backend FastAPI | **Lambda** | Cloud Run | Exécute l'image Docker à la demande. Zéro requête, zéro machine, zéro coût. |
| Image Docker | **ECR** | Artifact Registry | Garde les cinq dernières versions du backend. |
| Fichiers du front | **S3** | Cloud Storage | Contient le HTML, le JS et le CSS compilés. Privé. |
| Adresse publique | **CloudFront** | Cloud CDN et Load Balancing | Sert le site depuis un point proche du visiteur et transmet `/v1/*` au backend. |
| Agent IA | **Bedrock** | Vertex AI | Rédige les questions et le rapport avec Amazon Nova 2 Lite. Ne calcule jamais. |
| Conversation en cours | **DynamoDB** | Firestore | Garde l'état anonyme d'une conversation. Remplace Redis. |
| Droits | **IAM** | IAM | Dit qui peut faire quoi. Remplace la plupart des secrets. |
| Secrets | **Secrets Manager** | Secret Manager | Prêt à servir, vide pour l'instant (voir plus bas). |
| Journaux | **CloudWatch Logs** | Cloud Logging | Sortie du backend, gardée 14 jours. Aucune valeur de cas n'y figure. |
| Mémoire de Terraform | **S3** | Cloud Storage | Un second bucket, privé, garde ce que Terraform sait des services créés. |

### Pourquoi le front n'est pas un conteneur

Une fois compilée, l'application Angular n'est plus qu'un dossier de fichiers : c'est le navigateur
qui l'exécute. Un conteneur ne ferait que les distribuer, plus lentement et plus cher que CloudFront.
Le front reste indépendant : son dépôt, son déploiement.

### Trois dépôts

| Dépôt | Décide de | Appliqué par |
|---|---|---|
| `Devolu_back_source` | Le code du backend | Un push sur `prod` |
| `Devolu_front_source` | Le code du site | Un push sur `prod` |
| `Devolu_infra` (privé) | Les services, leurs réglages et les droits, en Terraform | Un lancement manuel, après lecture du plan |

Les deux premiers ne peuvent que livrer du code : ils n'ont le droit ni de créer ni de supprimer un
service.

### Où sont les secrets

Il n'en reste aucun. En local, le backend a besoin d'une clé Gemini. Sur AWS, Lambda porte un **rôle
IAM**, une identité temporaire renouvelée par AWS, et Bedrock comme DynamoDB vérifient ce rôle.
GitHub fait de même : il présente un jeton signé (« je suis ce dépôt, branche `prod` ») et reçoit un
rôle pour une heure. Il n'y a donc aucune clé à voler ni à renouveler.

Le jour où un vrai secret apparaît (le mot de passe d'un Neo4j hébergé, par exemple) :

1. dans `Devolu_infra`, passer `avec_secret` à `true` et appliquer le socle (environ 0,40 $ par
   mois) ;
2. dans la console Secrets Manager, ouvrir `devolu/backend` et y mettre un objet JSON dont les clés
   sont des champs de `src/devolu/settings.py`, par exemple `{"neo4j_password": "…"}` ;
3. dans `Devolu_infra`, donner à `identifiant_secret` la valeur `devolu/backend`, puis appliquer les
   services.

## Première mise en ligne

À faire une fois, dans cet ordre.

### 1. Protéger le portefeuille

Le site est public : n'importe qui peut provoquer des appels facturés. Le plan gratuit d'AWS
s'arrête quand ses crédits sont épuisés. **Avant de passer au plan payant**, fixez un plafond de
dépense dans les [réglages AWS](https://settings.aws.com).

### 2. Vérifier le modèle

Dans la console, région **eu-north-1 (Stockholm)** : Amazon Bedrock → choisir **Nova 2 Lite** dans le
catalogue → envoyer « bonjour ». Il doit répondre.

**Et Claude ?** À la première mise en ligne, AWS refusait les modèles Claude récents à ce compte
(« Erreur 403, … is not available for this account »). Ce n'est pas un problème de droits IAM : seul
AWS peut lever ce blocage, par un ticket « Account and billing » au support. Une fois Claude Haiku 5.5
disponible dans la console, remplacez les deux modèles de `services/variables.tf` (dépôt
`Devolu_infra`) par `bedrock/converse/eu.anthropic.claude-haiku-5-5`, puis appliquez.

### 3. Créer les services

Le README de `Devolu_infra` donne la marche à suivre.

### 4. Donner les rôles à GitHub

Depuis votre machine, avec votre numéro de compte AWS :

```bash
gh variable set AWS_REGION -R Walliodasu/Devolu_back_source -b eu-north-1
gh variable set AWS_REGION -R Walliodasu/Devolu_front_source -b eu-north-1
gh variable set AWS_DEPLOY_ROLE_ARN -R Walliodasu/Devolu_back_source \
  -b "arn:aws:iam::<compte>:role/devolu-deploiement-back"
gh variable set AWS_DEPLOY_ROLE_ARN -R Walliodasu/Devolu_front_source \
  -b "arn:aws:iam::<compte>:role/devolu-deploiement-front"
gh variable set SITE_BUCKET -R Walliodasu/Devolu_front_source -b "devolu-front-<compte>"
gh variable set SITE_ADRESSE -R Walliodasu/Devolu_front_source -b "https://xxxx.cloudfront.net"
```

### 5. Pousser `prod`, le back d'abord

```bash
git push origin main:prod     # dans Devolu_back_source, puis dans Devolu_front_source
```

L'adresse du site s'affiche dans le résumé du déploiement du front (onglet Actions).

## Au quotidien

`main` sert à travailler : un push y lance les tests, rien d'autre. Pour mettre en ligne :

```bash
git push origin main:prod
```

La CI rejoue tous les tests, puis construit, déploie et vérifie. Si un test échoue, rien n'est
déployé. Si le nouveau backend ne répond pas, l'ancienne image est remise en service. Quand un changement d'API touche
les deux dépôts, déployez le back d'abord.

**Revenir en arrière** : `git revert <commit>` sur `main`, puis pousser `main:prod`.

**Changer de modèle, de mémoire ou une variable d'environnement** : dans `Devolu_infra`, pas ici. Les
modèles sont `modele_rapide` (questions) et `modele_redaction` (rapport). Les droits couvrent les modèles Claude et Nova des profils `eu.`.

## Coûts

Ordres de grandeur pour un site de démonstration ; les tarifs officiels font foi.

| Service | Au repos | À l'usage |
|---|---|---|
| Lambda | 0 | Palier gratuit mensuel, très au-dessus des besoins d'une démonstration |
| CloudFront, S3 | quelques centimes au plus | Palier gratuit mensuel pour CloudFront |
| DynamoDB | 0 | Fractions de centime par conversation |
| ECR | moins de 0,10 $ par mois | |
| Bedrock (Nova 2 Lite) | 0 | Fractions de centime par conversation |
| Secrets Manager | 0 (0,40 $ par mois si activé) | |

## En cas de problème

| Symptôme | Cause probable | Remède |
|---|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | Variable `AWS_DEPLOY_ROLE_ARN` absente ou intervertie entre les deux dépôts, ou branche autre que `prod` | Revoir l'étape 4 |
| Le déploiement du back échoue, le site marche encore | La nouvelle image ne répond pas, l'ancienne a été remise | Lire l'étape « Vérifier le backend déployé » dans Actions |
| Le site s'affiche, l'API répond 403 | Empreinte du corps absente ou droit CloudFront manquant | Vérifier l'en-tête `x-amz-content-sha256` dans le navigateur |
| Les calculs marchent, la conversation échoue | Modèle non activé | Refaire l'étape 2, puis lire le journal ci-dessous |
| Première réponse lente (environ 4 s) | Démarrage à froid | Normal après une période calme |

Journal du backend en direct, depuis CloudShell :

```bash
aws logs tail /aws/lambda/devolu-api --follow
```

### Erreurs du site

Le site s'exécute dans le navigateur du visiteur : AWS ne voit pas ses pannes. En production, il les
signale donc à l'API (`POST /v1/journal/erreur-site`), qui les écrit dans ce même journal. Un
rapport contient la page, le type d'erreur, le commit publié et l'endroit du code, jamais le message
ni une valeur du cas. Il ne couvre pas une panne antérieure au démarrage d'Angular.

Dans la console : CloudWatch → Logs Insights, groupe `/aws/lambda/devolu-api`, puis :

```
fields @timestamp, page, type_exception, version_site, fichier_js, ligne_js, colonne_js
| filter event = "erreur_site"
| sort @timestamp desc
```

Pour retrouver la ligne d'origine : ouvrir `https://<adresse du site>/<fichier_js>`, puis les outils
de développement du navigateur (F12), onglet Sources, et aller à `ligne_js:colonne_js`. Le navigateur
affiche le TypeScript correspondant, car les cartes de code source sont publiées avec le site : le
code est déjà public, elles ne révèlent rien de plus.

## Tout supprimer

Depuis le dépôt `Devolu_infra`, avec `terraform destroy`. La distribution CloudFront est protégée
(`prevent_destroy`) : retirer d'abord cette protection, car l'adresse du site sera perdue.
