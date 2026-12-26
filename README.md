# Dévolu — Backend

Simulateur de succession qui traite les cas que les simulateurs gratuits abandonnent : enfant
prédécédé représenté par ses descendants, donations antérieures rappelables, assurance-vie à
primes avant et après 70 ans, bien démembré, usufruit du conjoint, bel-enfant légataire. **Chaque
euro de droits calculé remonte à l'article de loi qui le fonde, dans sa version applicable à la
date du décès.**

L'interface Angular vit dans le dépôt frère
[`Devolu_front_source`](../Devolu_front_source) — captures d'écran dans son README.

## Trois promesses, tenues par construction

| Promesse | Comment |
|---|---|
| **Le serveur ne stocke rien.** | Aucune base utilisateur. Le cas voyage dans la requête ; seule la conversation guidée garde un état anonyme, inutilisable après deux heures (Redis en local, DynamoDB sur AWS, qui peut mettre quelques jours à effacer physiquement : ADR-016). Les prénoms ne quittent jamais le navigateur (ADR-005). |
| **Chaque montant est prouvé.** | Toute fonction qui produit un montant produit aussi ses `LigneCalcul` (libellé, détail, article, version). Le front rend chaque montant cliquable jusqu'à cette preuve. |
| **Le LLM ne calcule jamais.** | L'arithmétique et les règles sont du Python déterministe (`Decimal`, `Fraction`), testé sans LLM. Le LLM pose les questions et rédige ; un citateur déterministe supprime toute phrase dont un nombre n'est pas dans la trace du calcul. |

Et une quatrième : **une situation non couverte est signalée, jamais approximée** (représentation
à plusieurs niveaux avec abattement incertain, usufruit du conjoint sur un bien déjà démembré…).

## Démarrage

Prérequis : [`uv`](https://docs.astral.sh/uv/), Docker, et — pour la conversation guidée
seulement — une clé [Google AI Studio](https://aistudio.google.com/apikey) gratuite.

```bash
uv sync                 # dépendances et Python 3.12
cp .env.example .env    # puis renseigner DEVOLU_LLM_API_KEY (facultatif)
poe up                  # Redis et Neo4j en conteneurs locaux
poe serve               # API sur http://127.0.0.1:8000 — /docs, /healthz, /readyz
```

Sous Windows, si `poe` n'est pas sur le `PATH` : `.venv\Scripts\poe.exe serve`.

Le calcul direct (`POST /v1/simulation`) ne dépend ni de Redis ni du LLM. Sans Redis, la
conversation guidée répond un 503 explicite, que le front affiche avec un repli vers le calcul
direct.

## Vérifier

```bash
poe check               # ruff + mypy --strict + 478 tests unitaires
poe test-integration    # 41 tests contre Redis et Neo4j réels (après poe up)
poe eval                # rejoue le jeu de référence : 8 cas vérifiés, au centime
```

Le jeu de référence (`eval/cases/`) compte neuf cas, chacun accompagné de sa feuille de calcul
faite à la main (`<id>.md`) : socle conjoint et deux enfants, séparation de biens, représentation
sur une et deux générations, donations de moins et de plus de quinze ans, assurance-vie éclatée,
démembrement, bel-enfant. Huit sont vérifiés contre les textes ; le bel-enfant reste « à
vérifier ».

## Architecture

```
src/devolu/
  domain/       le droit et l'arithmétique — Python pur, aucun service externe
    resolvers/    R1 dévolution civile · R2 liquidation · R3 fiscalité
  ports/        les Protocol dont dépend le domaine (référentiel, LLM)
  adapters/     leurs implémentations : snapshot mémoire, Neo4j, Redis, LiteLLM, AWS
  agents/       la conversation LangGraph : élicitation, agent adverse, rédacteur, citateur
  api/          FastAPI, erreurs RFC 9457
referentiel/    le droit applicable, en YAML versionné — source de vérité (ADR-003)
eval/           jeu de référence et comparaison contre un LLM seul et un RAG vectoriel
docs/adr/       17 décisions d'architecture, une page chacune
```

Le calcul tourne sur un snapshot en mémoire du référentiel ; Neo4j en est une projection
reconstructible (`poe load-referentiel`), contrôlée équivalente par des tests de contrat.

## Production : AWS

Un push sur la branche `prod` rejoue la CI puis déploie, sans clé AWS stockée chez GitHub. Le
backend tourne dans Lambda, le front dans S3 et CloudFront, le modèle de langage dans Bedrock,
l'état des conversations dans DynamoDB. Rien n'est allumé quand personne n'utilise le site.
Ces services sont décrits en Terraform dans un dépôt dédié (ADR-017).
Guide complet, écrit pour quelqu'un qui débute sur AWS : [docs/deploiement-aws.md](docs/deploiement-aws.md).

## Développement : 0 €

En développement, tout tourne en local (Docker Compose) ou sur des paliers gratuits : Neo4j Community, Redis, Gemini
via une clé Google AI Studio gratuite appelée par LiteLLM.

Le palier gratuit de Gemini est limité (quelques requêtes par minute, une vingtaine par jour et par
modèle) : le routeur respecte le délai imposé par le quota, et met chaque réponse en cache disque
pour rejouer un cas sans réseau.

## Limites connues

- Dévolution limitée à l'ordre des descendants (et au conjoint) : pas encore de succession
  dévolue aux parents, frères et sœurs.
- La comparaison chiffrée contre un LLM seul et un RAG vectoriel (`poe eval-rapport`) consomme
  le quota LLM gratuit ; elle n'est pas encore publiée. Le relevé de deux simulateurs en ligne
  (`eval/simulateurs_manuels.json`) reste à faire à la main.
- Simulation informative : elle ne remplace pas un notaire.
