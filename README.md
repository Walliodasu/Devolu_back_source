# Dévolu — Backend

Simulateur de transmission patrimoniale (succession, donation) qui traite les cas que les
simulateurs gratuits abandonnent : familles recomposées, enfant prédécédé, donations antérieures
rappelables, assurance-vie à plusieurs bénéficiaires, démembrement de propriété. Chaque euro de
droits calculé remonte à l'article de loi qui le justifie, dans sa version applicable.

**Le serveur ne stocke rien.** L'état d'un cas (arbre familial, biens, donations) vit dans le
navigateur et dans la mémoire du processus le temps d'une requête. Aucune base de données
utilisateur.

> Ce dépôt est en cours de construction. Le plan d'implémentation complet, phase par phase, avec
> les décisions structurantes et leur justification, vit dans [`.claude/TODO.md`](.claude/TODO.md).
> Le tableau comparatif contre un LLM seul, un RAG vectoriel et deux simulateurs gratuits — le
> livrable central du projet — sera publié ici en fin de POC (phase P6).

## Démarrage local

Prérequis : [`uv`](https://docs.astral.sh/uv/) et Docker.

```bash
uv sync                # installe les dépendances et le toolchain Python 3.12
poe up                 # démarre Redis (Neo4j arrive en phase P5, voir ADR-002)
poe check              # lint + typecheck (mypy --strict sur domain/ et ports/) + tests
poe serve               # API locale sur http://localhost:8000 (/healthz, /readyz)
```

Configuration : copier `.env.example` en `.env` et adapter. Voir `src/devolu/settings.py` pour la
liste complète des variables et leur statut (obligatoire / optionnel selon la phase).

## Infrastructure : 0 €, sans GCP

Tout tourne en local (Docker Compose) ou sur des paliers gratuits : Neo4j Community, Redis, et une
clé [Google AI Studio](https://aistudio.google.com/apikey) gratuite pour le LLM (Gemini), appelée
via LiteLLM. Détail complet dans `.claude/TODO.md`, §0 bis.

## Architecture, en une phrase

Le graphe (Neo4j) porte le référentiel de règles et sert la traçabilité et le sous-graphe de
preuve. Le solveur (Python pur, sans base ni LLM) fait l'arithmétique. Le LLM (LangGraph)
interroge, questionne et rédige — il ne calcule ni ne décide jamais.
