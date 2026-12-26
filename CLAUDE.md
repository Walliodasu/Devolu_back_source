# Dévolu — Backend

Simulateur de transmission patrimoniale, moteur GraphRAG **sans persistance côté serveur**. Ce
fichier fixe les conventions du dépôt pour que chaque session (humaine ou agent) parte du même
point plutôt que de les réinventer. Le plan d'implémentation détaillé, phase par phase, vit dans
`.claude/TODO.md` — c'est la référence à consulter avant d'écrire quoi que ce soit ; ce fichier-ci
ne fait que résumer ce qui doit rester stable d'une phase à l'autre.

## Ce que ce projet promet, et qui contraint tout le reste

- **Le serveur ne stocke rien.** Aucune table, aucun document, aucune ligne représentant un cas
  utilisateur ne survit à la requête qui l'a produite. Neo4j ne contient que le référentiel
  juridique, public et identique pour tout le monde.
- **Chaque montant remonte à un article de loi versionné.** Une fonction qui produit un montant
  produit aussi ses `LigneCalcul` : la traçabilité est dans la signature de retour, jamais
  ajoutée après coup ni déduite d'un log.
- **Le LLM ne calcule ni ne décide jamais.** Il interroge (élicitation), rédige et reformule ;
  l'arithmétique et toutes les décisions de règles sont du Python déterministe, testé sans LLM.
- **Une configuration non couverte est signalée, jamais approximée.** Pas de valeur par défaut
  silencieuse sur un cas juridique non tranché.

## Outillage

| Outil | Rôle |
|---|---|
| `uv` | Gestion des dépendances et du toolchain Python (remplace pip/venv/pyenv). |
| `poethepoet` (`poe`) | Tâches de développement — remplace `make`, absent sous Windows. |
| `ruff` | Lint + format, configuration unique dans `pyproject.toml`. |
| `mypy --strict` | Sur `src/devolu/domain` et `src/devolu/ports` dès le départ ; le reste du dépôt suit lot par lot, jamais l'inverse. |
| `pytest` + `hypothesis` | Tests unitaires et tests basés sur des propriétés (invariants du domaine). |

Commandes courantes : `uv sync` (installe), `poe check` (lint + typecheck + tests), `poe up`/`poe down`
(services Docker), `poe serve` (API en local).

## Conventions de code

- **Français dans le domaine métier.** Les noms de modules, classes et fonctions qui touchent au
  droit ou au calcul (`devolution`, `abattement`, `quote_part`, `rappel_fiscal`…) sont en
  français, pour rester lisibles par un juriste relisant le code sans traduire mentalement.
  L'infrastructure générique (`settings`, `errors`, `logging`, noms de tests) reste en anglais
  quand c'est le terme standard de l'écosystème (`Settings`, `main.py`).
- **`Decimal`, jamais `float`, pour un montant.** `Fraction`, jamais `Decimal`, pour une
  quote-part civile (voir ADR-004). Un test de sécurité (`tests/security/test_pas_de_float.py`,
  à partir de la phase P2) fait échouer la CI si `float` apparaît dans `domain/`.
- **Aucun `HTTPException` nu.** Toute erreur API passe par `ProblemDetail`
  (`src/devolu/api/errors.py`, RFC 9457).
- **Aucun `os.environ` direct.** Toute configuration transite par `devolu.settings.get_settings()`.
- **Aucune valeur de cas dans un log.** `devolu.observability.logging` filtre les événements par
  liste blanche de clés — ajouter une clé est une décision explicite, jamais un effet de bord.
- **Ports avant adaptateurs.** Le domaine (`domain/`) ne connaît jamais Neo4j, Redis ou un SDK
  LLM directement : il dépend de `Protocol` définis dans `ports/`, implémentés dans `adapters/`.
  Le domaine se teste donc sans aucun service externe.
- **`create_app()` est la seule façon de construire l'application.** Pas d'`app = FastAPI()` au
  niveau module ailleurs ; le serveur se lance en mode factory (`uvicorn devolu.main:create_app
  --factory`) pour que l'import du module n'ait aucun effet de bord.

## Infrastructure

**Production : AWS** (ADR-016, ADR-017, `docs/deploiement-aws.md`). Seul un push sur `prod`
déploie, et il ne livre que du code. Tout service AWS se décrit en Terraform dans le dépôt
`Devolu_infra`, jamais à la main dans la console ; rien qui se facture au
repos ; un droit IAM plutôt qu'un secret chaque fois que c'est possible. `boto3` ne s'importe que
dans `adapters/aws/`.

**Développement : 0 €, sans GCP.** Contrainte explicite du projet (voir `.claude/TODO.md`, §0 bis) :
aucun service Google Cloud payant. Neo4j Community et Redis tournent en conteneurs Docker locaux (`compose.yaml`) ; le LLM
est appelé via une clé Google AI Studio **gratuite**, par LiteLLM. Neo4j n'apparaît dans
`compose.yaml` qu'à partir de la phase P5 (voir ADR-002) : avant cette phase, le référentiel
tourne entièrement sur un snapshot en mémoire, et faire tourner Neo4j serait un service inutilisé.

## Où trouver quoi

- `.claude/TODO.md` — le plan d'implémentation complet, phase par phase, avec les décisions
  structurantes (D1 à D11) et leur justification.
- `docs/adr/` — une page par décision structurante, format ADR classique (contexte / décision /
  conséquences / statut).
- `referentiel/*.yaml` — la source de vérité du droit applicable (voir ADR-003). Neo4j en est une
  projection reconstructible, jamais l'inverse.
- `eval/cases/*.json` — le jeu de référence. Un cas sans sa feuille de calcul associée
  (`eval/cases/<id>.md`) n'est jamais considéré vérifié.

## Ne pas faire

- Ne pas ajouter SQLAlchemy, Alembic ou toute base relationnelle : ce projet n'en a pas besoin
  (voir le cahier des charges, §2.3 — « une strate entière du projet disparaît »).
- Ne pas écrire de Cypher hors de `adapters/neo4j/` et `scripts/load_referentiel.py`.
- Ne pas approximer une configuration juridique non couverte : la signaler comme telle.
- Ne pas transmettre de prénom, alias ou identité à l'API ni à un prompt LLM (voir ADR-005).
