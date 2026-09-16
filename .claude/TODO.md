# Dévolu — Backend · Plan d'implémentation

> Source : `devolu-cahier-des-charges.md` v1.0 (septembre 2026). Périmètre : **backend uniquement**.
> **Cible immédiate : un POC fonctionnel**, démontrable de bout en bout, sur des services **100 % gratuits,
> sans GCP** — Docker en local + clé **Google AI Studio gratuite** pour Gemini. Le plan complet (L0→L8)
> reste écrit plus bas et sert de suite ; le POC en est un sous-ensemble strict, jamais un chemin parallèle.
> État : **PLAN — aucune ligne de code écrite.**
> Thèse à protéger tout au long : *le graphe porte les règles, le solveur Python fait l'arithmétique,
> le LLM n'interroge et ne rédige jamais un calcul* — et **le serveur ne stocke rien**.

---
## 0. Contexte constaté (audit du 15/09/2026)

| Fait | Conséquence sur le plan |
|---|---|
| `Devolu_back_source` et `Devolu_front_source` : **0 commit**, 0 fichier, remotes GitHub distincts | Deux dépôts, pas de mono-repo. Le contrat entre les deux est **`openapi.json` publié en artefact CI**, consommé par le front via `openapi-typescript`. |
| Aucun `CLAUDE.md`, `CONTRIBUTING.md` ni code existant | **Aucun gabarit de code à imiter.** Le lot **L0 fixe les conventions** ; tous les lots suivants s'y conforment. |
| `Ariane_back_source` (projet prédécesseur cité au CDC) ne contient qu'un `.claude/TODO.md` — pas de code | Le gabarit disponible est **conventionnel, pas structurel** : on reprend ses choix d'outillage et son style (uv, poe, ruff, mypy strict, ADR, RFC 9457, structlog, ports/adapters) pour que les deux projets de portfolio se lisent pareil. |
| `make` absent (Windows) | **`poethepoet`** : tâches déclarées dans `pyproject.toml`, multiplateforme. Pas de Makefile. |
| `uv` / `poetry` absents ; Python 3.11.9 et 3.14.2 présents | Installer **`uv`** (`pip install uv`), qui gère aussi le toolchain. Cible **Python 3.12** (3.14 trop récent pour LangGraph/LiteLLM). |
| Docker 29 + Compose v2 présents | Neo4j + Redis en conteneurs locaux. |
| Node 24 présent | Suffit pour `openapi-typescript` en CI. |

**Écart de nature avec Ariane, qui simplifie tout** : pas de PostgreSQL, pas de SQLAlchemy, pas d'Alembic,
pas de multi-tenant, pas de RLS, pas de chiffrement applicatif, pas d'ingestion industrielle.
Le CDC §2.3 l'énonce : « une strate entière du projet disparaît ». Le plan ci-dessous en tire les conséquences.

---

## 0 bis. Contrainte d'infrastructure : 0 €, sans GCP

Tout le CDC §2.3 (Cloud Run, VM GCE, Vertex AI, budget 45-60 €/mois) est remplacé. **Coût mensuel visé : 0 €.**

| CDC (payant / GCP) | Remplacement retenu | Coût | Réserve |
|---|---|---|---|
| Vertex AI (Gemini) | **Google AI Studio**, clé gratuite, via **LiteLLM** (préfixe `gemini/`) | 0 € | Le palier gratuit prévoit une réutilisation des contenus soumis. **Ici c'est sans conséquence** : grâce à **D5**, un prompt ne contient que des `ref` opaques, des montants et des codes d'article — jamais une identité. C'est le seul projet des deux où le palier gratuit est réellement sain. |
| VM GCE pour Neo4j | **Neo4j 5 Community** en conteneur (APOC Core inclus) | 0 € | Option `AuraDB Free` si une démo en ligne devient nécessaire ; le référentiel (~60 articles) tient très largement dans le plafond. |
| Memorystore / Redis | `redis:7-alpine` en conteneur | 0 € | — |
| Cloud Run | **Docker Compose en local** pour le POC | 0 € | Démo publique reportée après le POC (Fly.io / Koyeb / Render free tier). Le `Dockerfile` est écrit dès P0 pour que ce soit un non-événement. |
| Secret Manager | `.env` non versionné + `pydantic-settings` ; `.env.example` versionné | 0 € | Écart assumé ; sans base de données utilisateur, l'exposition est très faible. |
| Langfuse auto-hébergé sur VM | **OpenTelemetry → exporteur console** en dev ; Langfuse Cloud free tier (UE) branché seulement en P6 | 0 € | Le self-host v3 (ClickHouse + MinIO) est disproportionné pour un POC. |
| Terraform GCP | Hors périmètre POC ; `compose.yaml` + `poe` font foi | 0 € | — |
| GitHub Actions | Gratuit (dépôt public) | 0 € | Le job `eval` tourne **hors ligne** grâce au cache LLM ; il ne consomme pas le quota Gemini. |

**Modèles LLM** : deux alias dans `.env`, `DEVOLU_LLM_MODEL_FAST` et `..._STRONG`, tous deux sur un modèle
Gemini du palier gratuit. Changer de fournisseur = une ligne. Le quota gratuit est journalier : d'où le
**cache LLM persistant** (clé `sha256(modèle + prompt)`) dès P6, qui sert aussi la reproductibilité.

---

## 0 ter. Périmètre du POC, et ce qui attend

Le POC doit prouver la thèse — *chaque euro remonte à un article versionné, et le moteur tient les cas que
les simulateurs gratuits ratent* — pas couvrir le droit des successions.

**Dans le POC**

- Dévolution en **ligne directe** : conjoint survivant + descendants, représentation à profondeur
  quelconque, réserve et quotité disponible.
- Régimes matrimoniaux : **communauté réduite aux acquêts** et **séparation de biens**.
- Donations antérieures et **rappel fiscal des quinze ans**.
- **Assurance-vie** sous les deux régimes (art. 990 I et 757 B) sur un même contrat.
- **Démembrement** au barème de l'art. 669.
- Abattements par lien de parenté, **bel-enfant** (art. 788 III bis) et **handicap** cumulable.
- Traçabilité intégrale : chaque `LigneCalcul` porte son article, sa version et son URL Légifrance.
- API sans état : `POST /v1/simulation`, `/v1/devolution`, `/v1/droits` + référentiel public en lecture.
- **Sous-graphe de preuve** servi depuis Neo4j (UC-04, l'écran signature).
- LangGraph **minimal** : élicitation, agent adverse, citateur.
- **9 cas de référence au centime**, et le comparatif contre un LLM seul et un RAG vectoriel.

**Reporté après le POC** (déjà décrit dans les lots L0→L8 plus bas)

- Ordres 2, 3 et 4 (père et mère, frères et sœurs, ascendants et collatéraux ordinaires) et la **fente** —
  **signalés comme `configuration_non_geree`**, jamais approximés. Cela retire du POC les cas 13 et 14.
- Famille recomposée au sens du cas 11 (enfants d'un premier lit **et** communs) et le cas 07
  (deux donations à fenêtres différentes) : ils n'ajoutent pas de mécanique nouvelle, seulement du volume
  de vérification juridique.
- Explorateur public du référentiel (UC-08), export PDF (UC-07), scénarios comparés (UC-05, R4).
- Déploiement public et Terraform.

**Le jeu de référence du POC : 9 cas** repris de l'annexe A du CDC —
`01` socle, `02` séparation de biens, `03` représentation une souche, **`04` représentation à deux
niveaux**, `05` donation à 12 ans, `06` donation à 16 ans, **`09` assurance-vie éclatée 990 I / 757 B**,
`10` démembrement à 67 ans, **`12` bel-enfant**. Les trois en gras sont les cas de démonstration désignés
par le CDC ; `12` est l'exemple qui ouvre le cahier des charges.

**Séquence du POC** — chaque phase `P*` est un sous-ensemble du lot `L*` correspondant, décrit en détail
plus bas. Ce qui est retiré l'est explicitement, jamais par omission.

| Phase | Contenu | Lot de rattachement | Durée |
|---|---|---|---|
| **P0** ✅ | Socle 0 € : `uv`, `poe`, `ruff`, `mypy --strict`, `compose.yaml` (redis), `Dockerfile`, CI, erreurs RFC 9457, `/healthz` | L0 entier | 3 j — **fait** |
| **P1** ✅ | Les **9 cas** + `eval/harness.py` + vérification des articles sur Légifrance | L1 réduit (9 cas au lieu de 15) | 1 sem. — **fait** |
| **P2** ✅ | Domaine pur : `values`, `FamilyGraph`, traversées, `expr`, `trace` | L2 entier | 1 sem. — **fait** |
| **P3** ✅ | Référentiel **YAML + snapshot mémoire uniquement** — Neo4j repoussé en P5 | L3 moins l'adaptateur Neo4j | 3 j — **fait** |
| **P4** ⭐ | R1 + R2 + R3 → **9/9 au centime, zéro LLM** | L4 + L5, ordre 1 seulement | 2 sem. — **fait (2026-09-15)** |
| **P5** ✅ | API FastAPI sans état + OpenAPI ; puis Neo4j comme 2ᵉ implémentation du port + sous-graphe de preuve | L6 (6b) + L3 (adaptateur) | 1 sem. — **fait (2026-09-15)** |
| **P6** | LangGraph minimal (élicitation, adverse, citateur) sur Gemini gratuit + comparatif des baselines | L7 réduit + L8 (comparatif) | 1,5 sem. — **LangGraph minimal fait (2026-09-16) ; comparatif des baselines à suivre** |

**Total POC : ~6 semaines** à 13 h/semaine. Critère de fin : `POST /v1/simulation` répond en moins de
1,5 s sur les 9 cas, chaque montant renvoie à son article, et le tableau comparatif est écrit.

---
## 1. Lecture critique du cahier des charges

Six points où le CDC est incomplet, ambigu ou techniquement infaisable tel qu'écrit.
Chacun est tranché plus bas par une décision `D*`, ou renvoyé en §7 s'il demande un arbitrage.

### 1.1 `apoc.graph.fromData` ne permet **pas** la requête du §2.4 — blocage technique réel

Le CDC veut projeter le graphe familial « en mémoire via `CALL apoc.graph.fromData` », puis exécuter :

```cypher
MATCH chemin = (souche)<-[:ENFANT_DE*1..6]-(representant:Personne)
```

Or `apoc.graph.fromData` produit un **graphe virtuel** : un objet retourné, non indexé, **non interrogeable
par `MATCH`**. Un chemin de longueur variable exige des nœuds réellement écrits. Les deux seules sorties
sont donc : (a) écrire le graphe familial dans Neo4j puis le supprimer — ce qui contredit frontalement la
promesse « rien n'est persisté », ouvre un risque de fuite inter-requêtes et de concurrence ; ou (b) faire
la traversée **en Python pur**. Un arbre familial fait 5 à 30 nœuds : un parcours en largeur coûte quelques
microsecondes contre quelques millisecondes par aller-retour Neo4j. → **D1**.

### 1.2 Le chemin chaud ne supporte pas d'aller-retour base

`POST /v1/simulation` vise **< 1,5 s p95** (CDC §1.8) et `POST /v1/scenarios` relance R1→R3 sur *chaque*
variante (CDC §2.5 R4). Avec 20 scénarios × 10 lectures de référentiel, un accès Neo4j par lecture rend la
cible inatteignable. Le référentiel fait ~60 articles : il tient intégralement en mémoire. → **D2**.

### 1.3 Le CDC confond deux masses qui ne sont pas la même

- La **masse de calcul civile** (C. civ. art. 922) sert à déterminer réserve et quotité disponible :
  actif net **+ donations rapportables réunies fictivement**, à leur valeur au décès.
- L'**assiette fiscale** (CGI art. 784) sert à calculer les droits : part taxable **+ donations de moins
  de quinze ans**, à leur valeur *au jour de la donation*.

Les deux périmètres, les deux dates de valorisation et les deux fenêtres temporelles diffèrent. Le CDC §2.5
ne les distingue pas (R2 produit une `Masse` unique). Les confondre est l'erreur classique du domaine, et
elle fausserait silencieusement réserve *et* droits. → **D6**.

### 1.4 Le rappel fiscal ne consomme pas que l'abattement

Le CDC §1 et la requête Cypher §2.4 ne modélisent que la consommation de l'abattement. L'article 784 al. 3
du CGI prévoit en outre que les droits sont liquidés **en ajoutant la valeur des donations antérieures** à
la part taxable : les **tranches basses du barème sont elles aussi consommées**. Sur le cas 05 du jeu de
référence (donation de 80 000 € il y a 12 ans), ignorer ce point donne un résultat faux tout en paraissant
juste. **À trancher texte en main au lot L1**, avant d'écrire R3 : c'est exactement le type d'erreur que
le risque R1 du CDC désigne comme critique.

### 1.5 L'option du conjoint survivant n'est pas une donnée calculable

En présence d'enfants tous communs, l'article 757 du Code civil ouvre au conjoint une **option** entre le
quart en pleine propriété et la totalité en usufruit. Personne ne peut la deviner : ni le moteur, ni le LLM.
Le CDC dit « appliquer les droits du conjoint survivant » sans dire comment l'option est traitée. → **D7**.

### 1.6 Le checkpoint Redis contient les données du cas

Le CDC §1.6 promet « aucune donnée dans les prompts », puis §2.3 place l'état LangGraph — qui contient
`case: FamilyGraph`, donc les `alias` éventuellement saisis par l'utilisateur — dans Redis pendant 2 h.
La promesse et l'architecture ne coïncident pas tout à fait. La correction est peu coûteuse et se prend
maintenant, parce qu'elle change le contrat d'API : **les prénoms ne quittent jamais le navigateur**. → **D5**.

---

## 2. Choix structurants (tranchés — voir §7 pour le raisonnement)

- **D1 · Le graphe familial ne touche jamais Neo4j.** Les traversées (représentation à profondeur inconnue,
  souches, degrés) sont du **Python pur** sur une structure immuable. Conséquences : la promesse « rien
  n'est persisté » devient **vraie par construction et testable** (aucune clause d'écriture Cypher dans le
  dépôt hors chargeur de référentiel) ; R1→R3 sont testables **sans aucune base** ; la latence p95 cesse
  d'être un sujet. *Engageant : c'est le squelette de tout le domaine.*
  → La thèse « graphe » du CDC survit intacte : le graphe sert la **traçabilité** (Regle → ArticleLoi →
  Citation), le **sous-graphe de preuve** et la **requête inverse** « que change une modification de cet
  article » — pas l'arithmétique. C'est déjà la réponse prévue au risque R4 (CDC §5).
- **D2 · Le référentiel est chargé une fois en snapshot immuable.** `ReferentielSnapshot` construit au
  démarrage (et sur bump de version), indexé par `as_of`. Neo4j est la **source d'autorité et la surface
  d'exploration publique** (UC-08, sous-graphe de preuve), pas le chemin chaud. *Engageant, mais isolé
  derrière le port `ReferentielReader`.*
- **D3 · Le YAML versionné est la source de vérité du référentiel ; Neo4j en est une projection
  reconstructible.** `referentiel/*.yaml` est diffable en revue de PR et relisible par un étudiant en
  notariat (mitigation R1 du CDC). `poe load-referentiel` reconstruit le graphe de zéro, idempotent.
  *Engageant : définit le sens de toutes les écritures.*
- **D4 · Les quotes-parts civiles sont des `fractions.Fraction` exactes.** `Decimal` n'apparaît qu'au
  passage à l'euro. Motif : l'invariant « la somme des quotes-parts vaut exactement 1 » doit être vrai
  *exactement*, y compris pour 1/3 réparti en souches (1/3 → 1/6 + 1/6). En `Decimal`, il est faux.
  *Engageant : c'est dans la signature de R1, R2 et de tous les schémas de sortie.*
- **D5 · Aucun prénom ne quitte le navigateur.** L'API ne connaît que des `ref` opaques (`p1`, `p2`…) ;
  la table `ref → prénom` vit dans le `SignalStore` Angular. Conséquences : « aucune donnée dans les
  prompts » devient vrai par construction ; le checkpoint Redis est anonyme sans traitement ; le test
  automatisé exigé au CDC §1.6 se réduit à une validation de schéma (`alias` **absent** du modèle d'entrée).
  *Engageant : contrat d'API, à figer avant le front.*
- **D6 · Deux masses distinctes, jamais fusionnées.** `MasseCivile` (art. 922 → réserve, quotité
  disponible) et `AssietteFiscale` (art. 784 → droits). R2 produit les deux. *Engageant : modèle de données.*
- **D7 · L'option du conjoint est une entrée, jamais une supposition.** `option_conjoint:
  Literal["quart_pp", "usufruit_total", "non_exercee"]`. Si `non_exercee`, R1 retourne **les deux
  branches** chiffrées plutôt qu'un choix arbitraire — c'est la NFR « aveu d'ignorance » appliquée, et
  c'est aussi un bon écran produit. *Engageant : forme de sortie de R1.*
- **D8 · Élicitation et agent adverse : détection déterministe, LLM uniquement pour formuler.** Un
  `MissingFact` n'est émis que si une **règle effectivement atteinte** dans le calcul a réclamé le fait
  absent ; la question est donc *dérivée du calcul*, pas d'une liste rédigée par un LLM. C'est ce qui rend
  la NFR « aucune question inutile » **testable** (voir L7). *Réversible.*
- **D9 · Bitemporalité dans le modèle dès L3, un seul axe exposé en v1.** `valid_from`/`valid_to` (quand la
  règle s'applique) et `recorded_at` (quand nous l'avons connue). L'API expose `as_of` ; `X-Known-As-Of`
  reste optionnel. Motif : rejouer une simulation d'hier à l'identique après une réforme (risque R2 du CDC).
  *Réversible côté API, engageant côté données.*
- **D10 · Les règles d'arrondi sont des données du référentiel, pas du code.** L'arrondi des DMTG et celui
  de l'assiette sont des règles fiscales datées : `RegleArrondi {portee, unite, mode}` dans le YAML.
  *Réversible.*
- **D11 · Deux dépôts, contrat OpenAPI.** Aucun code partagé back/front. `poe openapi` publie l'artefact.

---

## 3. Arborescence cible

```
Devolu_back_source/
├─ pyproject.toml              # uv + ruff + mypy strict + poe
├─ compose.yaml                # neo4j:5-community (APOC), redis:7-alpine
├─ Dockerfile                  # multi-stage, utilisateur non-root
├─ .env.example
├─ .github/workflows/ci.yml
├─ CLAUDE.md                   # conventions figées (écrit en L0)
├─ docs/adr/                   # ADR-001..011 = les décisions D1..D11
├─ referentiel/                # ⭐ SOURCE DE VÉRITÉ (D3) — YAML relu à la main
│  ├─ articles.yaml            # CGI 669, 750 ter, 757 B, 777, 779, 784, 788, 790 G, 990 I
│  │                           # C. civ. 720-767, 912-930
│  ├─ abattements.yaml
│  ├─ baremes.yaml             # tranches par lien de parenté
│  ├─ bareme_usufruit.yaml     # art. 669, par tranche d'âge révolu
│  ├─ liens_parente.yaml
│  ├─ conditions.yaml          # expressions évaluables (bel-enfant, handicap…)
│  ├─ regimes_matrimoniaux.yaml
│  ├─ arrondis.yaml            # D10
│  └─ citations.yaml           # extrait + ancre + URL Légifrance
├─ eval/
│  ├─ schema.py                # schéma Pydantic d'un cas
│  ├─ cases/*.json             # ⭐ les 15 cas (livrable de L1)
│  ├─ harness.py               # exécution + métriques + rapport Markdown
│  └─ baselines/               # llm_seul.py, rag_vectoriel.py (L8)
├─ src/devolu/
│  ├─ settings.py              # pydantic-settings, source unique de configuration
│  ├─ main.py                  # create_app() -> FastAPI
│  ├─ domain/                  # PUR — aucun I/O, aucun import Neo4j/LLM
│  │  ├─ values.py             # Argent(Decimal), QuotePart(Fraction), Periode, Bitemporel
│  │  ├─ case/
│  │  │  ├─ models.py          # Personne, Bien, Contrat, Prime, Donation, FamilyGraph
│  │  │  └─ traversals.py      # ⭐ souches, représentation, degrés, ordres — Python pur (D1)
│  │  ├─ referentiel/          # modèles de l'ontologie (§2.4)
│  │  ├─ expr.py               # évaluateur de Condition (AST liste blanche, jamais eval)
│  │  ├─ trace.py              # LigneCalcul, Preuve — la traçabilité est un type, pas un log
│  │  ├─ errors.py             # DomainError -> ConfigurationNonGeree, ReferentielIncomplet…
│  │  └─ resolvers/
│  │     ├─ r1_devolution.py
│  │     ├─ r2_liquidation.py
│  │     ├─ r3_fiscalite.py
│  │     └─ r4_scenarios.py
│  ├─ ports/                   # Protocols : ReferentielReader, LLM, Clock
│  ├─ adapters/
│  │  ├─ neo4j/{driver,referentiel_repository,queries/*.cypher}
│  │  ├─ memory/snapshot.py    # ⭐ ReferentielSnapshot (D2) — impl. du même port
│  │  ├─ redis/checkpoints.py
│  │  └─ llm/{router,cache,guards,prompts/}
│  ├─ agents/
│  │  ├─ state.py              # SimulationState (CDC §2.6)
│  │  ├─ graph.py
│  │  └─ nodes/{elicitor,adversary,redactor,citator}.py
│  ├─ api/{deps,errors,routers/,schemas/}
│  └─ observability/{logging,tracing}.py
├─ scripts/load_referentiel.py  # YAML -> Neo4j, idempotent
└─ tests/{unit,integration,security,contract,eval}/
```

---

## L0 — Socle du dépôt et conventions · ~0,5 semaine — ✅ FAIT (phase P0, 2026-09-15)

**Objectif** : `uv sync && poe check` vert sur un squelette vide, CI verte avant toute logique métier.

- [x] `pyproject.toml` — Python 3.12 (installé via `uv python install`, absent en local au départ).
      Deps : `fastapi`, `uvicorn`, `pydantic>=2`, `pydantic-settings`, `neo4j`, `redis`, `langgraph`,
      `langgraph-checkpoint-redis`, `litellm`, `structlog`, `opentelemetry-sdk`, `pyyaml`. Dev :
      `pytest`, `pytest-asyncio`, `pytest-socket`, `hypothesis`, `testcontainers`, `ruff`, `mypy`,
      `pip-audit`, `poethepoet`. **Pas de SQLAlchemy, pas d'Alembic.**
- [x] Tâches `poe` : `check`, `lint`, `fmt`, `typecheck`, `test`, `up`/`down`, `load-referentiel`,
      `eval`, `openapi`, `serve` (mode factory uvicorn, voir plus bas).
- [x] `mypy --strict` sur `src/devolu/domain` et `src/devolu/ports` dès le départ (vert : aucun module
      n'y existe encore, mais la configuration est en place et vérifiée par la CI).
- [x] `compose.yaml` — **Redis seul** pour l'instant (écart assumé et documenté par rapport au plan
      initial, cf. décision Q4 : Neo4j n'arrive qu'en phase P5, pour ne pas faire tourner un service
      inutilisé avant que l'adaptateur qui le consomme existe). Validé manuellement contre un vrai
      conteneur Redis : `/readyz` répond `"redis": "ok"`.
- [x] `src/devolu/settings.py` — `env_prefix="DEVOLU_"`, `extra="forbid"`. `millesime_referentiel`
      est le seul champ obligatoire (décision Q3) ; `neo4j_*` et `llm_*` sont optionnels jusqu'à ce
      que leurs phases (P5, P6) les rendent nécessaires.
- [x] `src/devolu/api/errors.py` — `ProblemDetail` conforme RFC 9457 + `install_exception_handlers`.
      Couvre pour l'instant les erreurs de validation, HTTP et l'exception non gérée générique ; le
      mapping des erreurs de domaine (`DomainError`) s'ajoutera en P2/P4 quand ce type existera.
- [x] `src/devolu/observability/logging.py` — `structlog` JSON, filtre par liste blanche de clés.
- [x] `src/devolu/main.py` — `create_app()` en **mode factory** (`uvicorn devolu.main:create_app
      --factory`, pour qu'importer le module n'ait aucun effet de bord). `/healthz` (vivacité pure)
      et `/readyz` (honnête sur ce qui est effectivement branché : Neo4j et le référentiel sont
      annoncés `non_configure`/`non_charge` plutôt que simulés comme prêts).
- [x] `docs/adr/ADR-001..011.md` — les 11 ADR, un par décision D1 à D11.
- [x] `.github/workflows/ci.yml` — jobs `lint`, `typecheck`, `test-unit`, `audit`. **Écart assumé** :
      `test-integration` (Neo4j, P5), `openapi` (P5) et `eval` (P1) ne sont pas encore des jobs CI —
      ils seraient rouges par construction tant que leur contenu n'existe pas. Ajoutés phase par phase.
- [x] `CLAUDE.md` — conventions figées.
- [x] Stubs `scripts/export_openapi.py`, `scripts/load_referentiel.py`, `eval/harness.py` : chaque
      tâche `poe` correspondante est câblée dès maintenant et échoue proprement (`SystemExit(1)`,
      message explicite renvoyant à la phase qui l'implémentera), plutôt que de référencer un module
      qui n'existe pas.

**Tests (13, tous verts)** : `tests/unit/test_settings.py` (échec propre si `millesime_referentiel`
absent, rejet d'une variable inconnue) ; `tests/unit/test_errors.py` (exception non gérée → 500,
route inexistante → 404, corps invalide → 422, le tout en `application/problem+json` ; une requête
valide ne passe par aucun gestionnaire d'erreur) ; `tests/unit/test_main.py` (`/healthz`, `/readyz`
honnête) ; `tests/security/test_logs_sans_contenu.py` (un montant et un prénom journalisés
n'apparaissent jamais en sortie ; les clés de la liste blanche, elles, traversent le filtre).

**Sortie** : `poe check` vert (ruff + `mypy --strict` + 13 tests) ; `docker compose up -d` puis
`poe serve` validés manuellement — `/healthz` et `/readyz` répondent correctement contre un vrai
Redis. CI non encore exécutée sur GitHub (le dépôt n'a pas encore de remote poussé à ce stade).

**Vérification indépendante** (sous-agent distinct, consigne permanente à partir de cette phase) :
**verdict JAUNE**, 2 constats, tous deux corrigés le jour même. (1) `/readyz` ne capturait que
`redis.RedisError`, pas le `ValueError` que lève réellement `Redis.from_url()` sur une
`DEVOLU_REDIS_DSN` malformée — plantait en 500 au lieu de répondre `"indisponible"` ; corrigé,
test de régression ajouté. (2) `DEVOLU_MILLESIME_REFERENTIEL` fixée en CI (`test-unit`/`test-eval`)
n'a aujourd'hui aucun effet réel (`tests/conftest.py` isole les tests de l'environnement réel,
aucun test n'appelle `get_settings()` sans argument) — clarifié par un commentaire dans `ci.yml`
plutôt que laissé trompeur.

---

## L1 — Jeu de référence et harnais d'évaluation · ~1,5 semaine ⚠️ goulot — ✅ FAIT (phase P1, 2026-09-15)

**Objectif** : construire la mesure **avant** le moteur. C'est la semaine 1 du CDC et son *seul point de
non-retour* : « si tu n'y arrives pas, tu ne peux pas construire le moteur ».

> ⚠️ **Ce lot était juridique, pas technique.** Confirmé à l'usage : la recherche (Légifrance, JORF,
> Assemblée nationale) a pris l'essentiel du temps, le code une fraction.

- [x] **Articles fichés** dans `docs/referentiel-articles.md` — Code civil 734, 751-753, 757, 796-0 bis,
      913, 913-1, 914-1, 922, 1401, 1536 ; CGI 669, 777, 779, 784, 788 (III et IV), 757 B, 990 I. Chacun
      vérifié sur Légifrance le 2026-09-15 (au moins deux identifiants `LEGIARTI` pour les points sensibles),
      avec recoupement BOFiP/Doctrine.fr/vLex. **Écart assumé** : 750 ter (territorialité) et 790 G (dons
      familiaux de sommes d'argent) non fichés — hors périmètre des 9 cas retenus, à faire si le périmètre
      s'étend (cas 07/11/13/14/15).
- [x] **Les quatre points ouverts tranchés**, chacun avec sa propre ADR (et non un paragraphe de ce
      fichier, pour qu'ils survivent aux futures réécritures de ce plan) :
      **ADR-012** (a) — le rappel de l'art. 784 consomme bien les tranches, pas seulement l'abattement
      (texte : « inclus dans les tranches les plus élevées »).
      **ADR-013** (b) — la masse de la réserve (art. 922 C. civ.) réunit fictivement *toutes* les donations,
      sans la limite de quinze ans du rappel fiscal — deux fenêtres temporelles réellement différentes.
      **ADR-014** (c) — le barème de l'art. 669 s'exprime en âge *révolu* (on change de tranche le jour même
      de l'anniversaire, pas la veille).
      **ADR-015** (d) — ⚠️ **l'article 788 III bis n'est pas retenu comme étant en vigueur**, à l'inverse de
      la conclusion du CDC lui-même : quatre sources primaires/quasi-primaires concordantes (Légifrance ×2,
      Doctrine.fr, vLex, texte intégral du JO) n'en montrent pas trace, malgré l'adoption de l'amendement en
      première lecture. Marqué **confiance moyenne** — vérification humaine directe encore recommandée avant
      tout usage public de ce point précis (voir l'ADR pour le protocole exact).
- [x] `eval/schema.py` — `CasEval` autonome (pas encore `SimulationRequest`, qui n'existe qu'en P5 — voir
      la note du module sur l'ordre de dépendance), avec `EntreeCas`, `ResultatAttendu`, et un champ
      `statut: Literal["verifie","a_verifier"]` + `note` (obligatoire si `a_verifier`) qui n'était pas prévu
      au plan initial : ajouté pour appliquer la méthode retenue en réponse à Q2 (un cas incertain ne compte
      pas dans le score tant qu'il n'est pas confirmé).
- [x] `eval/cases/` — **9 cas sur les 15 de l'annexe A** (périmètre POC, voir §0 ter) : 01, 02, 03, 04, 05,
      06, 09, 10, 12. Chacun avec son couple `<id>.json` (calculable) + `<id>.md` (feuille de calcul
      lisible). Calculs produits par un calculateur Python indépendant et jetable (`Decimal`/`Fraction`
      exacts), transcrits ensuite — pas de calcul mental. Vérifications croisées internes : l'écart cas
      05/06 (16 000 €) égale exactement `80 000 € × 20 %` ; l'écart du cas 12 (8 602,80 €) est du même ordre
      que les « plus de 8 500 € » cités en ouverture du CDC. **Écart assumé** : cas 07, 08, 11, 13, 14, 15
      non produits (périmètre POC, voir §0 ter) ; cas 12 marqué `a_verifier` (voir ADR-015).
- [x] `eval/harness.py` — stub mis à jour : charge et valide déjà les 9 cas (`charger_cas()`), mais
      l'exécution contre un moteur reste un stub jusqu'à P4 (aucun résolveur n'existe encore).

**Tests (17 nouveaux, tous verts)** : `tests/eval/test_schema.py` — les 9 cas valident le schéma, `id`
uniques, chaque `attendu` porte au moins une source, **chaque cas a sa feuille de calcul** (`<id>.md`,
sinon le test échoue), les cas `a_verifier` portent une `note`, les familles annoncées au plan sont
couvertes, et le JSON brut ne contient jamais un flottant pour une quote-part (garde-fou sur ADR-004,
vérifié au niveau du fichier et pas seulement du type Python).
**Sortie** : `poe eval` charge et valide les 9 cas puis échoue proprement, faute de moteur — la ligne de
base est posée. Le contrat d'entrée (`EntreeCas`) est figé par l'usage avant que l'API (P5) ne soit écrite.

**Vérification indépendante** (sous-agent distinct, sans lecture préalable de l'ADR-015 pour le
volet le plus sensible) : **verdict VERT**. Volet A — les 9 cas recalculés de zéro, à partir des
seules données d'entrée, sans relire les feuilles de calcul existantes : **9/9 exacts au centime**.
Volet B — recherche indépendante (sources en partie différentes de celles déjà citées) sur
l'article 788 III bis : **conclusion identique à l'ADR-015** (non-adoption), avec la même réserve
de confiance (aucune lecture humaine directe de Légifrance dans un navigateur). Un constat mineur,
sans impact chiffré : `masse_civile` des cas 05 et 06 omettait la réunion fictive des donations de
l'ADR-013 (aucune limite de 15 ans, à la différence du rappel fiscal) — corrigé (300 000 € →
380 000 € dans les deux cas ; identique entre les deux, puisque seule l'assiette *fiscale* dépend
du délai de quinze ans, pas la masse *civile* — point pédagogique qui manquait aux deux feuilles
de calcul, ajouté).

---

## L2 — Noyau de domaine pur : valeurs et graphe familial · ~1 semaine — ✅ FAIT (phase P2, 2026-09-15)

**Objectif** : les briques pures, testables à 100 %, sans base ni réseau. C'est ici que **D1** se matérialise.

- [x] `domain/values.py` — `QuotePart = Fraction`, `RepartitionQuotesParts` (l'invariant `sum == 1` est
      vérifié dans `__post_init__`, la répartition figée en `MappingProxyType` pour une immutabilité
      réelle, pas seulement déclarée). `Argent = Decimal` (l'arrondi reste volontairement hors de ce
      module — c'est une donnée du référentiel, P3, pas du code en dur, conformément à **D10**).
      `Periode`, `Bitemporel.visible_a`, `age_revolu`.
- [x] `domain/case/models.py` — `Personne`, `Bien`, `Contrat`, `Prime`, `Donation`, `LienEnfant`,
      `LienConjoint`, `Demembrement`. **Pas de champ `alias`** (**D5**). `FamilyGraph` immuable ; ses
      index (`enfants_de`, `parents_de`) sont des `functools.cached_property` plutôt que calculés dans
      `__post_init__` — **écart mineur assumé par rapport au plan** (qui suggérait `frozen=True,
      slots=True` partout) : `cached_property` a besoin d'un `__dict__` d'instance, incompatible avec
      `slots`, donc seul `FamilyGraph` y renonce ; les autres types du module restent `slots=True`.
- [x] `domain/case/traversals.py` — `souches`, `representants`, `degre_parente`, `ordre_appele`, tous
      triés par référence pour un résultat déterministe. `degre_parente` traite ligne directe et ligne
      collatérale par une seule définition (plus court chemin dans le graphe non orienté parent-enfant)
      — **précision qui n'était pas dans le plan initial**, ajoutée parce qu'elle couvre les deux cas
      sans code séparé. `ordre_appele` ne résout que l'ordre des descendants (périmètre POC, §0 ter) et
      lève `ConfigurationNonGeree` sinon, plutôt que de deviner les ordres 2 à 4.
- [x] `domain/expr.py` — `evaluer(expression, contexte) -> bool`, AST liste blanche, `min`/`max`/`age`
      (ce dernier délègue à `values.age_revolu`). Aucun accès aux builtins réels même par référence
      indirecte (`__builtins__` résout un dictionnaire vide dans l'espace d'exécution, pas le module).
- [x] `domain/trace.py` — `LigneCalcul` (libellé, montant, opération, article, version, détail, url) et
      `Preuve` (lignes + `total()`).
- [x] `domain/errors.py` — les 5 exceptions prévues.
- [x] `ports/clock.py` — `Clock` (Protocol) + `HorlogeFixe` pour les tests.

**Tests (86 au total, tous verts, dont 7 nouveaux fichiers)**
- `tests/unit/test_traversals.py` — hypothesis (300 exemples) : l'ensemble des représentants d'une
  souche est exactement l'ensemble des descendants vivants sans ascendant intermédiaire vivant sur leur
  chemin depuis la souche, caractérisation vérifiée **indépendamment** de l'algorithme de `representants`
  (par énumération de tous les chemins, pas par ré-implémentation de la même récursion) ; jamais de
  doublon. Plus des exemples déterministes **repris tels quels des cas 03 et 04 du jeu de référence**
  (P1) : les deux phases se vérifient mutuellement.
- `tests/unit/test_values.py`, `test_trace.py` — `RepartitionQuotesParts`, `Periode`, `Bitemporel`,
  `age_revolu` aux bornes (dont le cas du 29 février, traité par convention comme le 28 en année non
  bissextile — **précision non prévue au plan**, nécessaire pour que `age_revolu` soit total), `Preuve`.
- `tests/unit/test_expr.py` — 11 constructions interdites testées individuellement (dont l'accès aux
  builtins par référence indirecte, un angle mort qui n'était pas dans le plan initial).
- `tests/security/test_pas_de_float.py` — recherche `float(` et les annotations `float` en excluant
  explicitement docstrings et commentaires (sinon ce test se serait déclenché sur ses propres
  explications, et sur celles de `domain/values.py`) ; un test dédié vérifie que le détecteur lui-même
  détecte bien un cas positif construit exprès, pour qu'une régression du motif ne passe pas inaperçue.

**Sortie** : couverture **100 %** sur `domain/` (objectif : ≥ 95 %) — mesurée avec `pytest-cov`, ajouté
aux dépendances de développement (absent du plan initial). `mypy --strict` vert du premier coup sur les
7 nouveaux modules. Zéro dépendance à une base.

**Vérification indépendante** (sous-agent distinct, tentatives actives de contournement plutôt
qu'une simple relecture) : **verdict JAUNE**, 4 constats réels, tous corrigés le jour même — aucun
ne remettait en cause l'exactitude des résultats déjà produits, mais tous rompaient la promesse
« signaler proprement, jamais planter au hasard » que `domain/` se donne à lui-même.
(1) `expr.py` : une clé de `contexte` nommée `min`/`max`/`age` écrasait silencieusement la
fonction réelle et provoquait un `TypeError` brut au lieu d'`ExpressionInterdite` — corrigé par un
contrôle de collision explicite en tête d'`evaluer()`.
(2) `expr.py` : `_verifier` récursif sans limite de profondeur ; une longue chaîne `1+1+1+...`
sans parenthèses (donc jamais bloquée par la limite de CPython sur les parenthèses imbriquées)
provoquait un `RecursionError` non capturé — corrigé par une profondeur maximale explicite (50).
(3) `test_pas_de_float.py` ne détectait que `float(...)` et les annotations, jamais un littéral
flottant nu (`0.6`, `1e3`, le piège classique `Decimal(1.1)`) — pourtant la façon la plus probable
d'introduire un `float` en pratique — corrigé par un motif dédié, vérifié sans faux positif sur le
code existant avant d'être adopté.
(4) `traversals.py` : `souches()`/`ordre_appele()` ne validaient pas l'existence de `defunt` dans
le graphe ; une référence inconnue (faute de frappe côté appelant) produisait le même résultat
qu'une souche légitimement éteinte, un message trompeur — corrigé par un garde-fou explicite
(`KeyError`) dans `souches`, `representants` et `degre_parente`.
Chacun des quatre points est accompagné d'un test de régression nommé explicitement comme tel.

---

## L3 — Référentiel : ontologie, YAML, snapshot · ~1 semaine — ✅ FAIT (phase P3, 2026-09-15, mémoire uniquement)

**Objectif** : le référentiel du CDC §2.4, interrogeable par date, avec ses citations.
Critère du CDC semaine 2 : *une requête retourne le barème de l'usufruit pour un usufruitier de 67 ans,
avec sa citation* — **validé mot pour mot** (voir tests, plus bas).

> **Écart assumé (décision Q4)** : Neo4j est repoussé en P5 — ce lot ne couvre que le référentiel
> YAML et le snapshot mémoire, comme prévu au §0 ter. `adapters/neo4j/`, `referentiel_repository.py`,
> les fichiers `.cypher` et la vraie implémentation de `scripts/load_referentiel.py` restent à écrire
> en P5, avec `tests/contract/test_ports_equivalents.py` qui en dépend.

- [x] `domain/referentiel/models.py` — `ArticleLoi`, `Abattement`, `Bareme`, `TrancheBareme`,
      `LienParente`, `Condition`, `RegimeMatrimonial`, `BaremeUsufruit`, `PalierUsufruit`,
      `BaremeReserve`, `PalierReserve`, `Exoneration`, `Citation`, `RegleArrondi` (**D10**). Tous
      porteurs de `Bitemporel`, tous des `@dataclass(frozen=True)` — pas de Pydantic dans `domain/`
      (cohérent avec le choix déjà fait en P2). **Extensions non prévues au plan initial**, nécessaires
      après la vérification P1 : `Abattement.portee` (`par_beneficiaire`/`global` — distingue l'art.
      990 I de l'art. 757 B, une différence structurelle et non un détail) ; `BaremeReserve` séparé
      (la réserve dépend du nombre d'enfants, ce n'était pas dans le port d'origine tel quel).
- [x] `referentiel/*.yaml` (**D3**) — 10 fichiers (`articles`, `abattements`, `baremes`,
      `bareme_usufruit`, `bareme_reserve`, `liens_parente`, `regimes_matrimoniaux`, `exonerations`,
      `arrondis`, `citations`), scopés aux 9 cas du POC (§0 ter) — **écart assumé** : CGI art. 750 ter
      et 790 G non chargés, hors périmètre. Chaque valeur vient de la vérification P1
      (`docs/referentiel-articles.md`), jamais reprise du CDC sans vérification. **Aucune Condition
      chargée** : voir ADR-015, le référentiel ne reflète que le droit positif vérifié. **Piège
      trouvé et évité en écrivant les fichiers** : un `taux`/`unite` en YAML sans guillemets (`0.05`)
      est parsé comme `float` par PyYAML — vérifié empiriquement avant d'adopter la convention
      « guillemets obligatoires pour tout ce qui n'est pas un entier nu ».
- [x] `ports/referentiel.py` — `ReferentielReader(Protocol)`, 10 méthodes (les 9 du plan +
      `bareme_usufruit` séparé de `quotite_usufruit`, pour exposer aussi l'article et la citation du
      barème complet, pas seulement la quotité calculée). Chaque type retourné porte son
      `article_code`.
- [x] `adapters/memory/snapshot.py` (**D2**) — `ReferentielSnapshot`, chargé depuis le YAML, immuable.
      La sélection bitemporelle (quelle version d'une règle est visible à une date) est factorisée
      dans `domain/referentiel/bitemporel_select.py` plutôt que dupliquée dans chaque méthode —
      **refactor non prévu au plan**, décidé en cours de route en constatant la répétition, qui a
      aussi rendu le mécanisme testable sans aucun YAML (voir tests).
- [ ] `adapters/neo4j/*`, `scripts/load_referentiel.py` (implémentation réelle) — **reportés en P5**
      (décision Q4).

**Tests (34 nouveaux, tous verts)**
- `tests/unit/test_bareme_usufruit.py` — les 9 bornes de l'art. 669 (20/21 … 90/91 ans), chacune à la
  veille et au jour même de la bascule (ADR-014), plus la vérification `usufruit + nue-propriété = 1`.
- `tests/unit/test_bitemporel_select.py` — **remplace `test_bitemporel.py` du plan initial** : l'exemple
  prévu (deux `as_of` donnant deux abattements différents pour le bel-enfant) reposait sur l'existence
  de l'art. 788 III bis, qu'ADR-015 a infirmée. Le mécanisme de sélection bitemporelle est testé avec
  une réforme fictive construite à la main (indépendante de tout YAML), plutôt que de laisser le test
  sans objet ou d'attendre une vraie réforme pour l'exercer.
- `tests/unit/test_referentiel_snapshot.py` — 21 tests couvrant le reste de la surface du port
  (abattements cumulables, portée par bénéficiaire vs globale, réserve par nombre d'enfants, régimes,
  exonérations, citations, erreurs sur code/date inconnus).
- `tests/security/test_pas_de_cypher_hors_adapter.py`, `test_referentiel_lecture_seule.py` — écrits et
  verts dès maintenant bien qu'aucun Cypher n'existe encore dans le dépôt : le garde-fou est posé
  **avant** que P5 ait la moindre occasion de l'enfreindre, plutôt qu'après coup.

**Sortie** : `ReferentielSnapshot().quotite_usufruit(67, date(2026,9,15))` retourne `2/5`, avec sa
citation (`CGI-669`, extrait, URL Légifrance) accessible via `citations()` — le critère du CDC,
vérifié mot pour mot. `poe check` vert (161 tests), couverture `domain/` toujours 100 %,
`adapters/memory/` 98 % (le reste : chemins défensifs sur un référentiel volontairement corrompu,
non testés — valeur limitée pour un POC).

**Vérification indépendante** (sous-agent distinct, comparaison valeur par valeur du YAML contre
`docs/referentiel-articles.md` plutôt qu'une relecture du code, plus une tentative active
d'injection Cypher pour vérifier que les tests de sécurité détectent réellement une violation) :
**verdict JAUNE**, 2 constats, tous deux corrigés le jour même. **Aucune erreur de transcription
juridique trouvée** (le point le plus important de cet audit, qui aurait valu un ROUGE automatique).
(1) `bitemporel_select.visible()` ne détectait pas un chevauchement de deux versions d'une même
règle et retournait silencieusement le premier candidat trouvé dans l'ordre de la liste — donc
dans l'ordre du fichier YAML — plutôt que de signaler l'incohérence ; sans effet aujourd'hui
(aucun chevauchement réel dans les 10 fichiers), mais contraire à la NFR « signaler, jamais
approximer » dès qu'une réforme mal saisie ou Neo4j (P5, seconde source) en introduirait un.
Corrigé : nouvelle exception `ReferentielAmbigu`, levée si plus d'un candidat est visible à la même
date. (2) Le port n'exposait aucune méthode `bareme_reserve()` symétrique à `bareme_usufruit()` :
`BaremeReserve` (et son `article_code = "CCIV-913"`) existait dans le modèle et était chargé, mais
un futur résolveur n'avait aucun moyen de le citer via le port. Corrigé, sur le modèle exact de
`bareme_usufruit`.

---

## L4 — R1, le résolveur de dévolution · ~2 semaines ⭐ — ✅ FAIT (phase P4, 2026-09-15)

**« La partie la plus intéressante intellectuellement »** (CDC semaines 3-4). Aucun LLM ici.
Signature effectivement implémentée, conforme au plan :

```python
def resoudre_devolution(
    case: FamilyGraph, defunt: Ref, as_of: date,
    option_conjoint: OptionConjoint, ref: ReferentielReader,
) -> Devolution
```

> **Écart assumé (§0 ter)** : seul l'ordre des descendants (C. civ. art. 734, 1°) est résolu — pas
> de père/mère, collatéraux privilégiés, ascendants ni collatéraux ordinaires, et donc pas de fente
> (art. 746-749). Un défunt sans descendant lève `ConfigurationNonGeree`. Art. 757-1 (concours avec
> les père et mère) et art. 757-2 (conjoint seul) hors périmètre pour la même raison — aucun des 9
> cas ne les exerce.

- [x] `r1_devolution.py` — ordre des descendants (C. civ. art. 734, 1°), un seul ordre résolu.
- [x] **Représentation** — délégué à `case/traversals.representants` (L2), sans dupliquer la
      logique de parcours. Répartition par souche, en `Fraction` exacte (D4).
- [ ] Fente — hors périmètre (voir écart ci-dessus).
- [x] **Droits du conjoint survivant** (art. 757) — quart en pleine propriété si un seul enfant
      n'est pas commun (pas d'option) ; option quart_pp/usufruit_total si tous les enfants sont
      communs, y compris la branche `non_exercee` de la décision D7 qui retourne **les deux
      variantes** chiffrées plutôt que d'en deviner une. **Extension non prévue au plan initial**,
      nécessaire pour représenter correctement l'usufruit_total : `HeritierDevolution.demembrement`
      (`"aucun"`/`"nue_propriete"`/`"usufruit_total"`) — sans ce champ, un `quote_part` de `1` pour
      le conjoint et des `quote_part` sommant à `1` pour les enfants en nue-propriété auraient
      semblé se contredire (`somme != 1`) alors que les deux couches (usufruit, capital) sont
      simplement de nature différente.
- [x] **Réserve et quotité disponible** — art. 913, les souches comptant pour une tête (art. 913-1) ;
      retournées en `Fraction`, pas en euros (D6, R2/R3 les convertiront). Art. 914-1 (réserve du
      conjoint sans descendant) hors périmètre (aucune souche → `ConfigurationNonGeree` avant d'
      atteindre ce cas).
- [x] **PACS** — `LienPacs` **ajouté à `domain/case/models.py`** (absent de P2, qui n'en avait pas
      besoin) : `FamilyGraph.partenaire_pacs_de()`. R1 vérifie explicitement sa présence et
      l'exclut de la dévolution, avec un message nommé dans `configurations_non_gerees` — testé.
- [x] `configurations_non_gerees: tuple[str, ...]` — messages nommés (PACS ; absence de tout
      descendant, via l'exception `ConfigurationNonGeree`).
- [ ] Arêtes `REPRESENTE`/`HERITE_DE` matérialisées comme arêtes de graphe dédiées — **reporté** :
      `HeritierDevolution.souche`/`.represente` portent déjà cette information, la matérialisation
      en arêtes distinctes attend l'API (P5+) qui en a réellement besoin pour le dessin de l'arbre.

**Tests (25 nouveaux, tous verts)**
- `tests/unit/test_r1_representation.py` — cas 03 et 04, plus la vérification que la réserve compte
  les souches (têtes), pas les représentants individuels.
- `tests/unit/test_r1_conjoint.py` — **écart assumé** : le cas 11 du plan (famille recomposée) est
  hors périmètre POC ; rejoué directement sur `FamilyGraph` avec le même principe (un seul enfant
  non commun fait disparaître l'option). Couvre aussi `usufruit_total`, `non_exercee` (deux
  variantes), le conjoint prédécédé, et le piège PACS.
- `tests/unit/test_r1_invariants.py` — hypothesis (300 exemples × 3 propriétés + 200 × 1) :
  `sum(quotes_parts) == Fraction(1)` exactement, `reserve + quotite_disponible == 1`, une souche
  reçoit exactement la part de son auteur, aucun doublon.
- `tests/unit/test_r1_determinisme.py` — deux exécutions identiques ; deux instances de référentiel
  distinctes ; **l'ordre d'écriture des liens dans le cas source ne change pas le résultat**.
- `tests/unit/test_r1_golden.py` — **ajouté, non prévu nommément au plan** : les 7 cas du jeu de
  référence qui ont une dévolution civile directe (01, 02, 03, 04, 05, 06, 10) rejoués contre R1 et
  comparés aux `quotes_parts` de P1, cas par cas — la vérification la plus directe du critère de
  sortie.
- `tests/helpers_golden.py` — utilitaire partagé (pas un fichier de tests) : convertit un
  `EntreeCas` (P1) en `FamilyGraph` (P2), pour que tous les tests golden-set des résolveurs (R1 ici,
  R2/R3 plus tard) le réutilisent sans dupliquer la conversion.

**Sortie (critère du CDC)** : **les 7 cas comparables du jeu de référence donnent des quotes-parts
exactes** (les 2 restants, 09 et 12, ne testent pas la dévolution civile directe). `poe check` vert
(188 tests), couverture `domain/` toujours 100 %.

**Vérification indépendante** (sous-agent distinct, relecture du droit civil réel plutôt que des
tests déjà écrits — dont l'auteur aurait pu être complaisant avec sa propre implémentation) :
**verdict ROUGE, corrigé le jour même.** Un vrai défaut juridique, silencieux, non détecté par les
185 tests initiaux (dont la couverture domain/ affichait déjà 100 %) : `_heritiers_descendants`
divisait la part d'une souche **à plat** entre tous ses représentants finaux
(`part_par_souche / len(reps)`), au lieu de la **subdivision récursive par branche** qu'exige
l'art. 753 C. civ. (« par subdivision de souche »). Sur une souche à bifurcation interne (un
prédécédé dont un enfant est vivant et un autre lui-même prédécédé avec descendance), ce partage à
plat spolie le représentant du niveau le moins profond au bénéfice de ceux du niveau le plus
profond — démontré par l'agent avec un cas concret (Béatrice aurait reçu 1/8 au lieu de 1/4). Les 7
cas dorés et les propriétés hypothesis existantes ne pouvaient pas détecter ce défaut : aucun n'a de
souche à bifurcation interne, et les invariants hypothesis ne vérifiaient que des sommes agrégées
par souche, jamais la répartition interne entre branches.

**Corrigé en profondeur, pas en surface** : `case/traversals.py` (P2) — `Representant` porte
désormais un champ `part_relative: Fraction`, calculé par subdivision récursive (la part se divise
également entre les enfants à chaque échelon prédécédé, seule la part qui atteint un vivant lui est
attribuée) ; R1 multiplie `part_par_souche * representant.part_relative` au lieu de diviser à plat.
**Trou connexe découvert et traité en corrigeant** : une branche interne totalement éteinte sans
descendance (distincte d'une souche entière éteinte, cas légitime déjà géré par exclusion) lève
désormais explicitement `ConfigurationNonGeree` plutôt que de perdre silencieusement sa part — le
droit d'accroissement entre co-représentants d'une même souche n'est pas dans le périmètre du POC,
et le dire est plus honnête que de laisser l'invariant « somme = 1 » se rompre en silence.

5 nouveaux tests de régression, dont un invariant hypothesis (`sum(part_relative) == 1` par
souche) et la reproduction exacte du cas signalé par l'agent. 188 tests au total, tous verts,
`domain/` toujours 100 %.

**Re-vérification ciblée sur ce correctif précis** (vu la gravité du premier constat, un second
sous-agent indépendant a spécifiquement cherché des défauts de la même famille dans le correctif
lui-même, plutôt qu'un audit complet refait de zéro) : **second verdict ROUGE**, corrigé le jour
même. La subdivision récursive elle-même s'est révélée solide (reproduite par l'agent sur des cas
plus profonds — 4 niveaux — et plus asymétriques que celui déjà corrigé, tous exacts), mais le
premier correctif avait introduit une **régression réelle** : le critère local `degre == 1` pour
distinguer « souche entière éteinte » (légitime) de « branche interne éteinte » (à signaler)
faisait planter tout le résolveur sur un cas de famille pourtant ordinaire — une lignée à enfant
unique s'éteignant sans aucune bifurcation à un degré ≥ 2 (ex. un prédécédé dont l'unique enfant
est lui-même prédécédé sans descendance), que le code *avant même le premier correctif* traitait
correctement. Aggravant relevé par l'agent : `_souches_peuplees` n'entourait cet appel d'aucun
`try/except`, donc l'exception faisait échouer **toute** la résolution du cas, y compris les
souches parfaitement saines par ailleurs.

**Corrigé par une décision en deux passes**, comme l'agent l'a recommandé : la question « lever ou
retourner une liste vide » ne peut pas se trancher localement au moment où une branche s'éteint —
elle dépend d'une information globale à la souche entière (est-ce que *toute* la souche est
éteinte, à quelque degré que ce soit, ou est-ce qu'*au moins un* représentant existe ailleurs
pendant qu'une branche s'éteint sans lui). `representants()` calcule maintenant les deux
informations pendant un unique parcours récursif, puis décide après coup : liste vide si aucun
représentant nulle part, erreur explicite seulement si au moins un représentant existe *et* qu'une
branche s'est éteinte sans descendance ailleurs dans la même souche.

2 tests de régression supplémentaires, dont un qui distingue explicitement les deux situations
côte à côte pour qu'elles ne se reconfondent plus. **190 tests au total, tous verts**, `domain/`
toujours 100 %. Aucune troisième vérification lancée à ce stade — la re-vérification ciblée n'a
trouvé aucun autre défaut de cette famille (réserve, variantes du conjoint, autres appelants de
`representants()` tous vérifiés par l'agent et corrects).

---

## L5 — R2 liquidation et R3 fiscalité · ~2 semaines ⭐⭐ jalon décisif

**C'est le lot qui valide la thèse technique du projet** (CDC semaine 6 : *les 15 cas au centime, sans
aucun LLM dans le chemin*). En dessous de 15/15, ne pas passer à L6 : le problème est dans les données.

### 5a — R2, liquidation

```python
def liquider(case, devolution, as_of, ref) -> Liquidation
    # -> MasseCivile (art. 922) + AssietteFiscale (art. 784) — D6
```

- [x] **Liquidation du régime matrimonial** — communauté réduite aux acquêts (la moitié des acquêts
      **sort** de la succession) et séparation de biens. Le `quote_part_commune` vient du référentiel,
      pas du code. *C'est l'étape que « beaucoup de simulateurs gratuits sautent », CDC §Assiette.*
- [x] **Actif net** — actif brut moins passif, avec la ligne de calcul correspondante. *Aucun passif
      dans `EntreeCas` au périmètre POC (§0 ter) : la soustraction reste explicite dans le code plutôt
      que supprimée, pour qu'un futur cas avec dettes n'ait qu'un champ à brancher.*
- [x] **Démembrement** — barème de l'art. 669 appliqué selon l'**âge révolu** de l'usufruitier à la date de
      la transmission ; `age_revolu` de L2 ; la quotité est une `Fraction` issue du référentiel. Trois
      cas couverts : pleine propriété, nue-propriété (valorisée), usufruit (0 €, l'usufruit s'éteint au
      décès sans droits, C. civ. art. 617 — **ajouté au référentiel pendant L5**, non anticipé par le
      chargement initial qui ne portait que sur les 9 cas du POC).
- [x] **Sortie de l'assurance-vie de la masse civile** — hors succession : ni réserve, ni masse
      partageable ; elle suit sa propre chaîne en R3.
- [x] **Masse civile de l'art. 922** — actif net **+ réunion fictive des donations rapportables**, valeur
      au décès → c'est **elle** qui porte réserve et quotité disponible (**D6**).
- [ ] Biens exonérés isolés (`Exoneration` du référentiel), chacun avec son article. *Non exercé par les
      9 cas du POC (aucune exonération de bien isolé, seulement des exonérations de bénéficiaire —
      conjoint/PACS, déjà couvertes par R3) : reporté au périmètre étendu.*

### 5b — R3, fiscalité

```python
def calculer_droits(liquidation, devolution, donations, as_of, ref) -> Fiscalite
```

- [x] **Lien de parenté et abattement** — via `classifier_lien_parente` pour les legs et l'assurance-vie
      (les héritiers civils arrivent déjà étiquetés par R1). *Périmètre POC réduit par rapport au plan
      initial : seuls enfant/conjoint/partenaire de PACS sont distingués, le reste retombe sur `"autre"`
      — frère/sœur, neveu/nièce et parent éloigné ne sont exercés par aucun des 9 cas. Le bel-enfant
      (cas 12) passe par l'abattement résiduel `"autre"`, conformément à l'ADR-015 (art. 788 III bis jugé
      non en vigueur) ; le cumul handicap (art. 779 II) est câblé mais non exercé par les 9 cas.*
- [x] **Rappel fiscal des quinze ans** (art. 784) — fenêtre glissante **par donation** (cas 05/06), et
      double liquidation complète (abattement **et** tranches, ADR-012) : assiette cumulée depuis zéro,
      crédit des droits déjà dus sur la donation seule. Le sens de la borne (15 ans **révolus**, exclusif
      côté rappel) est testé aux cas 05 (12 ans, rappelable) et 06 (16 ans, non rappelable).
- [x] **Barème progressif** tranche par tranche, **chaque tranche produisant sa `LigneCalcul`**. Arrondi
      retiré de chaque tranche (voir plus bas) : les lignes portent leur valeur exacte, non arrondie.
- [x] **Exonérations totales** — conjoint survivant et partenaire de PACS (art. 796-0 bis), traitées comme
      une ligne sourcée et non comme un cas particulier codé en dur.
- [x] **Assurance-vie, les deux régimes** — éclatement des `Prime` selon l'âge du souscripteur au
      **versement** : art. 990 I (abattement de 152 500 € **par bénéficiaire**, sur capital) et art. 757 B
      (abattement global de 30 500 € **réparti au prorata**). Un même contrat relève des deux (cas 09).
      La fraction 757 B excédant son abattement rejoint le régime successoral ordinaire du bénéficiaire
      (le texte le prévoit explicitement) plutôt que d'être taxée dans le vide. **Non fait** : signaler
      les régimes antérieurs (contrats d'avant 1991, primes d'avant 1998) — aucun des 9 cas ne les
      exerce, reporté au périmètre étendu.
- [x] **Arrondi** appliqué en un seul point (**D10**) — décision prise pendant L5, différente de la
      première version écrite : arrondir chaque tranche *et* le total pouvait diverger d'arrondir
      seulement le total (l'art. 990 I introduit un taux à 4 décimales, 31,25 %, qui rend cet écart
      possible). `_appliquer_bareme` retourne désormais des valeurs exactes ; seul le montant final de
      droits dus par bénéficiaire passe par `regle_arrondi`.
- [ ] `avertissements: list[str]` par héritier — non fait, aucun des 9 cas n'en a nécessité. `Fiscalite`
      porte en revanche `assiette_fiscale` (voir Q3 ci-dessous) et `configurations_non_gerees` reste sur
      `Devolution` (R1), pas encore propagé jusqu'à `Fiscalite` — reporté, aucun des 9 cas n'a de
      configuration non gérée qui survive jusqu'à R3.

**Décision prise pendant L5, à documenter** : le plan ne définissait pas précisément ce que
`assiette_fiscale` (au niveau du cas, pas par héritier) devait représenter. Retenu : **actif net +
donations rappelables (< 15 ans) + legs, avant tout abattement individuel** — symétrique de la
masse civile (art. 922) mais bornée par la fenêtre de quinze ans du rappel fiscal (art. 784) au lieu
d'être sans limite, et incluant les legs (fiscalement transmis, à la différence de la masse civile
qui les exclut — hors périmètre POC pour le calcul de la réserve). Deux valeurs du jeu de référence
(`assiette_fiscale` des cas 05 et 06) ont été corrigées pour respecter cette définition — elles
confondaient l'assiette *individuelle* d'un héritier (nette de son propre abattement) avec l'assiette
du cas dans son ensemble ; voir la note ajoutée à `eval/cases/05-donation-12-ans.md` et
`06-donation-16-ans.md`. `abattement_residuel` (par héritier) a été précisé de la même façon : net des
seules donations déjà rappelées, jamais de la transmission en cours elle-même — corrigé sur les cas
01 à 04 et 10, voir la note ajoutée à `eval/cases/01-socle.md`.

Deux citations d'article codées en dur pendant l'écriture de R2 se sont révélées **fausses** à la
vérification (pas seulement absentes du référentiel) : « C. civ. art. 768 » (option de l'héritier,
sans rapport avec le calcul de l'actif net) et « C. civ. art. 815 » (droit de sortir de l'indivision,
sans rapport avec la valorisation d'une part) — détectées en construisant `test_tracabilite.py`, pas
par une relecture juridique a priori. Corrigées : la ligne « actif net » cite désormais l'art. 922
(dont elle est la composante de départ) et la ligne « part brute » reprend le `fondement_article` que
R1 a déjà établi pour cet héritier, plutôt que d'inventer une référence indépendante.

**Tests**
- [x] `tests/eval/test_golden_set.py` — ⭐ **les 9 cas au centime** (8 `verifie` + 1 `a_verifier`, cas
  12, exclu du score tant que l'ADR-015 n'est pas confirmée — voir Q2/Q3), exécutés sur le
  `ReferentielSnapshot`, **sans aucun appel réseau** (fixture `socket_disabled`, pytest-socket).
- [x] `tests/unit/test_r3_invariants.py` — hypothesis : droits jamais négatifs, part taxable jamais
  supérieure à la part brute, droits toujours arrondis au centime, droits croissants avec la part
  reçue (barème progressif), conjoint toujours exonéré quel que soit le montant.
- [x] `tests/unit/test_assurance_vie.py` — 990 I seul, 757 B seul (rejoint le régime successoral
  ordinaire), taux à 31,25 % au-delà de 700 000 €, répartition égale entre plusieurs bénéficiaires,
  classification correcte d'un bénéficiaire qui est aussi enfant du souscripteur.
- [x] `tests/unit/test_tracabilite.py` — ⭐ **toute** `LigneCalcul` produite par les 9 cas (R2 + R3) porte
  un `article` qui résout à une citation réelle du référentiel, avec extrait et URL non vides.
- [x] `tests/unit/test_r2_liquidation.py` — **ajouté, non prévu nommément au plan** : deux branches que
  les 9 cas n'exercent pas (défunt usufruitier, bien propre sous séparation de biens) et la
  traçabilité de la ligne « part brute » vers le fondement de R1.
- [x] `eval/harness.py` — **câblé au moteur** (était un stub d'attente depuis P1) : `poe eval` exécute
  désormais réellement les 9 cas et produit le rapport Markdown attendu, avec code de sortie non nul
  si un cas `verifie` s'écarte du résultat documenté.

**Sortie** : `poe eval` = **8/8 cas vérifiés au centime** (le 9ᵉ, `12-bel-enfant`, calculé et conforme à
l'hypothèse retenue mais hors score tant que l'ADR-015 n'est pas confirmée par une lecture humaine
directe — voir sa `note`), **zéro LLM dans le chemin**. `poe check` vert (257 tests), couverture
`domain/` 97 % (`r2_liquidation.py` 95 %, `r3_fiscalite.py` 93 % — branches non exercées par les 9 cas :
variante `usufruit_total`, legs d'un tiers autre que le défunt, années bissextiles du rappel fiscal).

**Vérification indépendante** (sous-agent distinct, relecture du droit fiscal réel plutôt que des
tests déjà écrits) : **verdict ROUGE, corrigé le jour même.** Le cœur de R2/R3 (double liquidation du
rappel fiscal ADR-012, barème de l'usufruit, corrections `assiette_fiscale`/`abattement_residuel`,
citations d'article) a été confirmé sain par recalcul manuel indépendant sur plusieurs cas. Deux vrais
défauts silencieux trouvés, les deux violant directement la NFR « aveu d'ignorance » (une
configuration non couverte doit être signalée, jamais approximée) :
1. **Abattement compté deux fois** quand un même bénéficiaire touche par plus d'un canal
   (succession civile, legs, excédent art. 757 B) : `calculer_droits` traitait ces trois canaux
   comme des boucles indépendantes, chacune attribuant son propre abattement plein sans savoir ce
   qu'un autre canal avait déjà accordé — sous-évaluait les droits dus de **20 000,00 €** pile sur
   le scénario qui l'a démontré (200 000 € par succession + 130 500 € de prime versée à 75 ans,
   même enfant unique bénéficiaire des deux). Le cas 09 documentait déjà ce trou dans sa propre
   `note` (« un cas combinant assurance-vie et succession civile devrait partager ce même
   abattement... ») mais le code, lui, ne signalait rien. **Corrigé** : `calculer_droits` détecte
   désormais, avant tout calcul, tout bénéficiaire présent sur plus d'un canal partageant
   l'abattement (part civile non nulle comptée, part civile nulle ignorée pour ne pas casser le cas
   09 lui-même) et lève `ConfigurationNonGeree` plutôt que de calculer un montant faux avec la même
   confiance apparente qu'un montant juste.
2. **`classifier_lien_parente` retombait sur `"autre"` (60 % dès le premier euro) pour un
   frère/sœur ou un neveu/nièce**, alors que `referentiel/abattements.yaml` et `baremes.yaml`
   chargent et vérifient ces abattements/barèmes depuis la phase P3 — un legs à une sœur était
   surtaxé de **23 656,00 €** par cette confusion (60 % sur 98 406 € au lieu de 35 %/45 % sur
   84 068 €). **Corrigé** : le classificateur détecte désormais frère/sœur (parent commun) et
   neveu/nièce (un parent du bénéficiaire est frère/sœur du donateur) via le graphe
   (`parents_de`), sans deviner ; `bareme_neveu_niece` (55 %, manquant du référentiel malgré son
   abattement déjà chargé) ajouté et vérifié (CGI art. 777/779 V). Un parent plus éloigné reste
   hors périmètre et retombe sur `"autre"` — approximation non signalée encore ouverte pour ce cas
   précis, documentée dans le docstring du classificateur.

Régressions ajoutées : `tests/unit/test_assurance_vie.py::test_beneficiaire_757b_et_succession_civile_signale_plutot_que_double_compter`,
`tests/unit/test_classification_lien_parente.py` (4 tests, dont la reproduction exacte du legs à
la sœur surtaxé). `poe eval` recontrôlé après correctif : toujours **8/8 au centime**, 262 tests.

**Deuxième vérification indépendante** (du correctif lui-même, même prudence qu'appliquée à R1) :
**verdict JAUNE.** Les deux défauts d'origine confirmés réellement corrigés, la citation du nouveau
`bareme_neveu_niece` confirmée exacte, la détection demi-frère/demi-sœur confirmée correcte (même
abattement et barème qu'un frère/sœur germain, seule la part *civile* diffère — hors périmètre
fiscal), aucun faux positif grand-parent/petit-enfant. Mais le garde-fou du premier correctif
sur-signalait : la condition d'enregistrement du canal 757 B testait « une prime existe après 70
ans », pas « sa fraction taxable après abattement l'est » — asymétrique avec les deux autres
canaux, qui eux testaient déjà un montant strictement positif. Deux scénarios pourtant
parfaitement calculables se faisaient bloquer à tort par `ConfigurationNonGeree` : (1) une prime
modeste après 70 ans (ex. 10 000 €, sous l'abattement de 30 500 €) combinée à une succession
civile ordinaire — plausiblement plus fréquent en réalité que le scénario ayant révélé le défaut
d'origine ; (2) un conjoint ou partenaire de PACS recevant par plusieurs canaux (succession civile
et legs), scénario de planification successorale banal, alors qu'un bénéficiaire totalement
exonéré ne consomme aucun abattement quel que soit le nombre de canaux — le garde-fou ne
vérifiait pas l'exonération. **Corrigé** : `_droits_assurance_vie_contrat` retourne désormais,
avec chaque résultat, si la fraction 757 B excédentaire est réellement non nulle
(`taxable_757b > 0`) ; `calculer_droits` calcule d'abord tous les canaux puis vérifie les
collisions sur ce signal réel (et non plus sur la simple existence d'une prime tardive), et exclut
tout bénéficiaire exonéré (`ref.exoneration`) avant de compter un canal. Régressions ajoutées :
`test_prime_757b_sous_labattement_ne_declenche_pas_le_garde_fou`,
`test_conjoint_multi_canal_exonere_ne_declenche_pas_le_garde_fou`. `poe eval` recontrôlé : toujours
**8/8 au centime**, 264 tests.

---

## L6 — R4 scénarios et API FastAPI · ~1,5 semaine

**Critère du CDC semaine 7** : `POST /v1/simulation` retourne un résultat complet et sourcé en **< 1,5 s**.

### 6a — R4, explorateur de scénarios (pur Python, déterministe)

- [ ] `r4_scenarios.py` — génération de variantes **bornée et déclarée** : donation immédiate (montants
      pris aux **seuils utiles** — abattement résiduel, bornes de tranches — et non par balayage continu),
      donation en nue-propriété, réallocation de clause bénéficiaire, changement de régime matrimonial.
      Chaque variante relance R1→R3 sur une copie du `FamilyGraph`. **Le budget de variantes est un
      paramètre, pas une heuristique** (déterminisme).
- [ ] `Scenario { libelle, delta_droits: Argent, contreparties: list[str], lignes: list[LigneCalcul] }` —
      **aucun champ `recommande`, aucun tri « meilleur »** : le produit compare, l'utilisateur décide
      (CDC §1.7, positionnement juridique). Les `contreparties` (irrévocabilité, perte de disponibilité)
      sont des constats attachés au **type** de scénario, dans le référentiel, pas une sortie de LLM.

### 6b — API

Toutes les routes sont **sans état** : le corps contient le cas complet (CDC §2.7).

**Écart de périmètre assumé (déjà acté §0 ter, « Reporté après le POC ») : R4/scénarios est hors
POC.** `Scenario`, `/v1/scenarios` n'existent donc pas — retirés de la liste ci-dessous plutôt que
laissés en `[ ]` trompeur.

- [x] `api/schemas/entree.py` — `SimulationRequest` (**sans `alias` — D5**, `extra="forbid"` sur
      chaque modèle), structurellement proche de `eval.schema.EntreeCas` mais indépendante par
      construction (voir sa docstring) ; `Personne.date_naissance` au lieu de
      `age_a_la_reference` (le champ « réel » du domaine, actuellement inerte côté résolveurs —
      aucun n'appelle encore `age_revolu`), et `liens_pacs` ajouté (absent d'`EntreeCas`, qui ne
      le modélisait pas encore).
- [x] `api/schemas/sortie.py` — `DevolutionOut`, `LiquidationOut`, `FiscaliteOut`, `DroitsHeritierOut`,
      `LigneCalculOut`, chacune avec un `.depuis(objet_domaine)` statique : pas de nouveau modèle,
      une traduction du domaine déjà défini. `Decimal` se sérialise en chaîne JSON exacte chez
      pydantic v2 (vérifié), `Fraction` en `"num/den"` (même convention que `eval/cases/*.json`).
- [x] `api/converters.py` — `construire_family_graph(SimulationRequest) -> FamilyGraph`, le seul
      point de la couche API qui connaît les deux mondes.
- [x] Routes de calcul : `POST /v1/devolution`, `/v1/liquidation`, `/v1/droits`, `/v1/simulation`.
      **Décision prise pendant P5, à documenter** : le plan ne précisait pas le comportement quand
      `defunt` n'a aucun descendant (ordre 1 seul géré). Retenu : `/v1/devolution` et
      `/v1/liquidation` laissent `ConfigurationNonGeree` remonter en 422 (rien à renvoyer sans
      dévolution) ; `/v1/droits` et `/v1/simulation` l'attrapent et répondent 200 avec
      `devolution`/`liquidation` à `null` et un `avertissement` explicite — la fiscalité
      (legs, assurance-vie) reste calculable sans dévolution civile (décision D6), et un legs isolé
      (cas 12) ne doit pas échouer juste parce qu'aucun descendant n'existe par ailleurs.
- [x] Routes publiques du référentiel (UC-08) : `GET /v1/referentiel/regles`, `/abattements?as_of=`,
      `/baremes/{code}?as_of=`, `/articles/{code}`, `Cache-Control: public, max-age=86400`. Limite
      documentée dans `api/routers/referentiel.py` : le port `ReferentielReader` n'a pas de méthode
      « lister tout », ces routes énumèrent donc une liste close de liens de parenté connus.
- [ ] `GET /v1/explications/{id}` et `/graphe` (partage d'un lien, adossé à Redis) — **non fait** :
      la partie « en ligne » de l'écart proposé est livrée (chaque réponse de calcul porte déjà ses
      `LigneCalcul`), pas la partie partage par identifiant opaque. Reporté, aucun cas du POC n'en
      a besoin.
- [x] `millesime_referentiel` et `mentions_legales` dans chaque réponse de calcul (`ReponseCalcul`,
      classe de base commune aux quatre réponses).
- [x] `api/deps.py` — `get_referentiel()` (singleton mémoïsé), `get_clock()`.
- [x] `poe openapi` — export réel (était un stub), `openapi.json` régénéré et vérifié à la racine.
- [x] `/readyz` étendu : le référentiel est désormais réellement chargé et interrogé (`"ok"`/
      `"indisponible"`), plus seulement annoncé `"non_charge"`.
- [x] `api/errors.py` — `DomainError` mappé en 500 générique, `ConfigurationNonGeree` (sa
      sous-classe la plus significative) en 422 dédié — la matérialisation HTTP directe de la NFR
      « aveu d'ignorance ».

**Tests**
- [x] `tests/integration/test_simulation_endpoint.py` — les 9 cas via HTTP, réponse complète et
      sourcée, **p95 < 1,5 s** (mesuré : sub-milliseconde par requête, très large marge), et la
      dégradation `devolution: null` + `avertissement` sur le cas 12.
- [x] `tests/contract/test_openapi_stable.py` — comparaison à un instantané versionné
      (`tests/contract/openapi_snapshot.json`, committé séparément d'`openapi.json` qui reste un
      artefact reconstruit, non versionné) plutôt qu'un diff Git direct sur un fichier ignoré.
- [x] `tests/security/test_aucune_donnee_nominative.py` — ⭐ `alias`/`prenom` rejetés en 422, plus
      une preuve structurelle (aucun des deux champs n'apparaît dans le schéma OpenAPI lui-même).
- [x] `tests/security/test_aucune_ecriture.py` — après une simulation complète (et cinq d'affilée),
      `MATCH (n) RETURN count(n)` dans Neo4j est inchangé. Marqué `integration` (voir ci-dessous).

**Sortie (première moitié de P5)** : serveur local fonctionnel — `poe serve` répond sur `/healthz`,
`/readyz` (référentiel `"ok"`), `/v1/simulation` (vérifié en HTTP réel, pas seulement `TestClient`,
sur le cas 01 : `31388.70 €`, identique au jeu de référence). `poe check` vert. `poe openapi`
produit un schéma stable.

### 6c — Neo4j, seconde implémentation du port référentiel (L3, décision Q4)

- [x] `compose.yaml` — service `neo4j:5-community` (image officielle gratuite, plugin APOC),
      identifiants de développement local uniquement (jamais utilisés hors de ce fichier).
- [x] `scripts/load_referentiel.py` — chargeur réel (était un stub), idempotent : chaque `MERGE`
      porte sur la clé naturelle d'une **version** (`code` + `valid_from`, ou `portee` + `valid_from`
      pour l'arrondi) — rejouable à volonté sans dupliquer. Vérifié par une double exécution
      consécutive (mêmes comptes de nœuds). Modèle de graphe documenté dans le module lui-même :
      `Article` fusionne `articles.yaml` + `citations.yaml` (1:1 par `article_code` dans ce
      référentiel) ; `Bareme`/`BaremeUsufruit`/`BaremeReserve` portent leurs tranches/paliers comme
      des nœuds enfants (`A_TRANCHE`/`A_PALIER`), recréés entièrement à chaque chargement plutôt que
      mis à jour un par un — ils n'ont aucune identité propre hors de leur parent.
- [x] `adapters/neo4j/snapshot.py` — `Neo4jReferentielSnapshot`, seconde implémentation de
      `ReferentielReader`. Délègue la sélection bitemporelle à `bitemporel_select.visible` — **la
      même fonction pure** que l'adaptateur mémoire, pas une réimplémentation en Cypher : les deux
      adaptateurs ne peuvent donc pas diverger sur la sémantique de sélection par construction.
      **Piège rencontré et corrigé** : Neo4j ne stocke jamais une propriété à `null` — une valeur
      absente à l'écriture (`SET n.x = null`, ou une clé nulle dans un littéral de map) est
      simplement **omise** du nœud, jamais conservée comme `null` lisible. Toute lecture d'un champ
      optionnel (`borne_sup` d'une tranche ouverte, `age_max_exclu` du dernier palier,
      `article_code` d'un arrondi, `renouvelable_ans`) doit donc utiliser `.get(...)`, jamais `[...]`
      — une confusion initiale a fait échouer la comparaison sur le barème `enfant` (dernière
      tranche, `borne_sup: null`) avant d'être repérée par l'égalité stricte avec l'adaptateur
      mémoire. **Second piège** : `datetime($recorded_at)` en Cypher crée un horodatage **zoné**
      (UTC par défaut) alors que le domaine attend un `datetime` naïf partout (`Bitemporel.
      recorded_at`) — corrigé en `localdatetime($recorded_at)` à l'écriture ; sans ce correctif,
      chaque comparaison d'égalité entre les deux adaptateurs échouait silencieusement sur le seul
      champ `recorded_at`.
- [x] Neo4j n'entre jamais dans le chemin de calcul chaud (**D2**, inchangé) : les résolveurs
      continuent d'interroger `adapters.memory.ReferentielSnapshot`. `/v1/referentiel/*` reste
      lui aussi sur l'adaptateur mémoire pour cette phase — l'équivalence stricte entre les deux
      étant désormais prouvée par `test_ports_equivalents.py`, rien n'empêche de basculer ces
      routes sur Neo4j plus tard sans changement de comportement, mais rien ne l'exigeait non plus.
- [x] `/readyz` étendu : Neo4j vérifié pour de vrai (`verify_connectivity()`) quand
      `DEVOLU_NEO4J_URI` est renseigné, `"non_configure"` sinon — jamais compté dans `pret` (D2 :
      absent du chemin de calcul, un déploiement fonctionne sans).
- [ ] Sous-graphe de preuve (UC-04) et requête inverse (« quelles règles changent si cet article est
      modifié ») — **non fait**, reporté : ce sont des capacités d'exploration qui attendent un
      consommateur réel (front, ou UC-08 explorateur public — lui-même hors POC, voir §0 ter), pas
      un gain à construire à l'aveugle.

**Tests**
- [x] `tests/contract/test_ports_equivalents.py` — ⭐ les deux adaptateurs répondent identiquement
      sur toute la surface du port (abattements, barèmes incluant les tranches, usufruit à tout âge
      testé, réserve, régimes, exonérations, arrondi, citations dans l'ordre demandé), et lèvent la
      même erreur (`ReferentielIncomplet`) sur une date hors plage. Marqué `integration` (voir
      `pyproject.toml`, `addopts` : exclu par défaut de `poe test`/`poe check`, exécuté via le
      nouveau `poe test-integration`).
- [x] `tests/security/test_aucune_ecriture.py` — voir plus haut.

**Sortie (P5 complet)** : `poe check` vert (283 tests), `poe test-integration` vert (40 tests, Neo4j
réellement démarré et chargé). `poe eval` toujours 8/8 au centime (R1-R3 non touchés par cette
moitié de P5). `poe load-referentiel` rejoué deux fois de suite sans duplication observée.

**Vérification indépendante** (sous-agent distinct, Neo4j réellement démarré plutôt qu'une
relecture de code seule) : **verdict VERT.** Idempotence reconfirmée par comptage direct des nœuds
après trois exécutions consécutives du chargeur (`Tranche`/`PalierUsufruit`/`PalierReserve` inclus,
aucun orphelin, aucun doublon). Équivalence des deux adaptateurs revérifiée champ par champ (pas
seulement `==`) sur le barème `enfant` (tranche ouverte), l'usufruit à des âges limites, l'arrondi
à `article_code` nul — précision `Decimal` et forme réduite des `Fraction` identiques des deux
côtés. `_lier_article` (interpolation du label dans le Cypher) confirmé sûr : les six sites d'appel
passent tous un littéral interne, jamais une donnée du YAML. Discipline lecture seule vérifiée en
la violant volontairement puis en constatant que les deux tests de garde-fou
(`test_pas_de_cypher_hors_adapter.py`, `test_referentiel_lecture_seule.py`) l'attrapent bien, avant
de tout annuler proprement. `/readyz` revérifié sous ses trois états (non configuré, joignable,
injoignable) : toujours 200, jamais de détail d'exception dans le corps, jamais compté dans
`statut`. Aucun défaut trouvé.

---

## L7 — LangGraph : élicitation, agent adverse, rédaction, citation · ~2 semaines — ✅ FAIT (phase P6, 2026-09-16, périmètre réduit — voir §0 ter : pas d'`optimizer`, pas de Langfuse/OpenTelemetry)

**Critère du CDC semaine 8** : l'agent adverse détecte une donation oubliée et relance une question pertinente. **Vérifié** (`tests/integration/test_adversary.py`, rejoué sur le cas 05).

- [x] `agents/state.py` — `SimulationState` **écrit pour ce périmètre**, pas repris du CDC §2.6 tel
      quel : le CDC ne fixe aucun schéma de champs exploitable, et le graphe minimal (pas
      d'`optimizer`) n'a pas les mêmes besoins que celui du CDC. Contrainte non anticipée, trouvée en
      construisant ce module : le checkpointer Redis (RedisJSON) ne sait sérialiser ni
      `FamilyGraph` (son `personnes` devient un `MappingProxyType`), ni `Devolution`/`DevolutionVariante`
      (elles portent des `Fraction`, décision D4) — l'état ne garde donc que la représentation pydantic
      du cas (`api.schemas.entree.SimulationRequest`) et les résultats de R2/R3 une fois chaque
      `Decimal` explicitement stringifié (voir le point 3 ci-dessous), jamais les objets du domaine nus.
- [x] `agents/graph.py` — la machine à états, **les solveurs en nœuds déterministes** :
      `elicitor → devolution → liquidation → fiscal → adversary → redactor → citator` (sans
      `optimizer`, hors périmètre POC), avec les deux boucles (`adversary → elicitor`,
      `citator → redactor`) et un **compteur d'itérations borné** (max 2 sur chaque boucle) pour
      garantir la terminaison.
- [x] `nodes/elicitor.py` (**D8**) — deux faits, et deux seulement, bouclent réellement :
      **l'âge de l'usufruitier** (`FaitManquant`, levée par `domain.resolvers.r2_liquidation` — un
      résolveur qui atteint la règle qui en a besoin, conformément à ADR-008 — et détectée *avant*
      l'appel aux résolveurs par l'agent adverse pour ne jamais planter en aval), et **l'option du
      conjoint** (art. 757, D7 — R1 la matérialise lui-même en renvoyant plusieurs
      `DevolutionVariante`, jamais une exception). Le régime matrimonial (même mécanisme que l'âge)
      n'est volontairement jamais bouclé : y répondre supposerait de faire apparaître un lien
      conjugal entier à partir d'une réponse en langage libre. Classer la réponse en valeur légale
      (`_classer_age`, `_classer_option_conjoint`) reste déterministe, jamais le LLM.
- [x] `nodes/adversary.py` (**D8**) — **détection déterministe** : aucune `Donation` déclarée, aucun
      `Contrat` d'assurance-vie, régime matrimonial absent, souche dont l'auteur est décédé sans
      descendance renseignée, usufruitier sans âge. Le LLM ne rédige que la relance. *Écart assumé
      vs CDC §2.6, qui marque cet agent « LLM : Oui » (voir ADR-008).*
- [x] `nodes/redactor.py` — rédige **à partir des `LigneCalcul` uniquement**, jamais du cas.
- [x] `nodes/citator.py` — déterministe : **tout nombre présent dans le texte rédigé doit apparaître
      dans les `LigneCalcul`**, sinon la phrase est supprimée. **Écart assumé** : la vérification
      porte sur la correspondance numérique phrase par phrase, pas sur un pointage explicite vers un
      nœud `Citation` du sous-graphe de preuve (UC-04) — ce second niveau appartient à l'explorateur
      public, hors périmètre P6 (§0 ter). Le taux d'affirmations non sourcées reste **0 % par
      construction** sur le critère implémenté.
- [x] `adapters/redis/checkpoints.py` — checkpointer Redis, `session_id` anonyme (uuid4), **TTL 2 h**
      posé à l'écriture. **Bug trouvé et corrigé en vérifiant contre un Redis réel plutôt qu'un
      `MemorySaver`** : le sérialiseur JSON de `langgraph-checkpoint-redis` (nécessaire à
      l'indexation RediSearch) encode un `Decimal` nu en `{"kwargs": {}}`, qui se relit en
      `Decimal("0")` — une perte de données silencieuse, jamais une exception. Corrigé en ne
      laissant plus jamais un `Decimal` nu atteindre l'état (`case` transite en
      `.model_dump(mode="json")`, `Liquidation`/`Fiscalite` via des convertisseurs dédiés qui
      stringifient chaque montant — voir `agents/state.py`). `compose.yaml` : `redis:7-alpine`
      remplacé par `redis/redis-stack-server` (toujours gratuit, toujours local) — un Redis nu n'a
      pas les commandes `FT.*` que `RedisSaver` exige.
- [x] `POST /v1/conversation` en **SSE** ; `POST /v1/conversation/{session_id}/repondre` pour la
      reprise après `interrupt()`. 404 propre si la session n'existe pas ou a expiré.
- [x] `adapters/llm/router.py` — LiteLLM, deux alias `fast` / `strong`. Cache disque persistant par
      `sha256(modèle + prompt)` pour la reproductibilité et la CI hors ligne.
- [x] `adapters/llm/guards.py` — garde-fou : refus d'émission si une valeur interpolée dans un prompt
      n'est ni une `Ref`, ni un montant, ni un code d'article. Redondant avec **D5**, et c'est voulu.
- [ ] Langfuse + OpenTelemetry — **reportés** (voir §8, « L7 compléments », déjà listés comme
      post-POC ; observabilité minimale déjà assurée par `observability.logging`, sans contenu de cas).

**Tests** (tous exécutés, `poe check` + `poe test-integration`)
- `tests/unit/test_elicitor_utile.py` — ⭐ **la NFR « aucune question inutile », rendue testable**,
  sur les deux faits qui bouclent (âge, option du conjoint) : rejouer le calcul avec deux réponses
  plausibles change bien le total des droits dans les deux cas.
- `tests/integration/test_adversary.py` — sur le cas 05 privé de sa donation, l'adverse relance ;
  avec la donation, il ne relance pas (zéro faux positif). Ne nécessite aucun service externe (ne
  porte pas le marqueur `integration` malgré son dossier).
- `tests/unit/test_citator.py` — une phrase contenant un nombre absent des `LigneCalcul` est
  supprimée, une phrase sans chiffre ou avec un montant réel survit.
- `tests/security/test_prompts_anonymes.py` — corpus de prompts réels couvrant les cinq constats de
  l'agent adverse : aucun ne contient autre chose qu'une `Ref`, un montant ou un article ; un prénom
  est explicitement refusé.
- `tests/integration/test_interrupt_resume.py` — élicitation puis reprise **contre un Redis
  réellement démarré** (marqué `integration`) : c'est ce test qui a débusqué le bug de
  sérialisation des `Decimal` ci-dessus. La clé Redis porte bien un TTL ≤ 7200 s.
- `tests/integration/test_conversation_endpoint.py` — le contrat HTTP/SSE de `POST /v1/conversation`
  et `.../repondre` (`MemorySaver`, pas de service externe) : question puis résultat, 404 sur une
  session inexistante, et le second bug trouvé en interrogeant le serveur réel plutôt qu'en
  supposant que les gestionnaires d'erreur globaux s'appliquent aussi en flux SSE — une fois le
  statut 200 envoyé, `ConfigurationNonGeree` non rattrapée dans le générateur cassait la connexion
  (`RuntimeError: response already started`) au lieu de devenir un `ProblemDetail` propre ; `_flux`
  la transforme désormais en événement `erreur` explicite.

**Vérification indépendante** (sous-agent distinct, contre Neo4j et Redis réellement démarrés,
pas une relecture de code seule) : **verdict ROUGE, quatre défauts trouvés et corrigés** —
1. **Non-terminaison** : le constat `regime_matrimonial` (`agents/nodes/adversary.py`) était
   classé `bloquant=True` alors qu'aucun nœud ne sait jamais le reboucler (seul l'âge de
   l'usufruitier l'est) — `_route_apres_adversary` rebouclait donc `adversary → elicitor`
   indéfiniment jusqu'à `GraphRecursionError`. Corrigé en `bloquant=False`.
2. **Avertissements dupliqués** : le même `ConfigurationNonGeree`/`FaitManquant` s'accumulait une
   fois par passage dans la boucle interne. Corrigé (`agents.graph._ajouter_avertissement`).
3. **Constats de silence perdus au-delà du budget** : au-delà de `MAX_ITERATIONS` constats de
   silence simultanés, les suivants n'étaient ni posés, ni actés en avertissement — silencieusement
   abandonnés, à l'encontre de la NFR « aveu d'ignorance ». Corrigé
   (`adversary._acter_sans_question`).
4. **`GraphRecursionError` non rattrapée** : révélée par le défaut n°1, elle échappait aux deux
   `except` de `_flux` et cassait la connexion SSE déjà démarrée. Un `except Exception` générique
   ferme ce trou.

Une cinquième découverte, plus structurelle qu'un bug de P6 à proprement parler : **`Ref` n'était
qu'une convention d'opacité (D5) jamais appliquée** — rien n'empêchait un `ref` nominatif
(`"Marie-Dupont"`) d'entrer par l'API (P5) et de traverser `LigneCalcul.libelle` jusqu'au prompt
non gardé d'`agents/nodes/redactor.py`. Corrigé en frontière HTTP : `domain.values.REF_PATTERN`
devient la source unique, appliquée via `api.schemas.entree.Ref` (contrainte pydantic) et réutilisée
par `adapters.llm.guards`. Au passage, `ConversationRequest.defunt` importait par erreur le `Ref`
non contraint plutôt que celui, contraint, d'`api.schemas.entree` — corrigé aussi.

Chaque défaut porte sa propre régression (`tests/unit/test_graph_termination.py`,
`tests/unit/test_conversation_flux_erreurs.py`, `tests/security/test_aucune_donnee_nominative.py`).
`poe check` (344 tests) et `poe test-integration` (41 tests) verts après correctifs.

---

## L8 — Le comparatif, durcissement, mise en ligne · ~1,5 semaine — comparatif ✅ FAIT (phase P6, 2026-09-16) ; durcissement/mise en ligne non commencés

**« Le livrable le plus important du projet pour un recruteur »** (CDC §2.9).

- [x] `eval/baselines/llm_seul.py` — les cas `verifie` posés en langage naturel à un LLM
      (`eval/baselines/recit.py::decrire_cas`), sans référentiel. Périmètre POC (9 cas), pas les 15.
- [x] `eval/baselines/rag_vectoriel.py` — RAG vectoriel naïf sur **le même corpus**
      (`referentiel/citations.yaml` + `articles.yaml`) via un index TF-IDF fait main (`IndexTfIdf`,
      décision Q1 — pas de modèle d'embeddings tiers, 0 € sans GCP), top-5, sans graphe. Non encore
      rejoué contre un vrai LLM à ce stade (aucune clé `DEVOLU_LLM_API_KEY` configurée dans cet
      environnement) : le pari du CDC (échec sur la représentation, le rappel fiscal, l'éclatement
      assurance-vie) reste à confirmer empiriquement au premier vrai `poe eval-rag-vectoriel`.
- [ ] Relevé manuel des **deux simulateurs gratuits** sur les cas 01 à 03 — tâche de Wassim (décision
      Q2), gabarit prêt dans `eval/simulateurs_manuels.json` (tout à `null`, affiche « à renseigner »
      tant que non rempli, jamais une valeur inventée).
- [x] `eval/rapport.py` — le tableau comparatif 4 colonnes (Dévolu / LLM seul / RAG vectoriel /
      simulateurs), avec la mention de ce que chaque baseline rate *sans le signaler*. **Pas encore
      en tête du README** (reporté avec le reste du « durcissement » ci-dessous) ; pas encore exécuté
      pour de vrai (nécessite la clé LLM).
- [ ] Mesure p95 de `/v1/simulation` sur les 9 cas, publiée. *(hors du sous-lot « comparatif »)*
- [ ] `Dockerfile` multi-stage non-root ; déploiement (cible à trancher, §7 Q1) ; `/healthz` exposant le
      **millésime** du référentiel.
- [ ] CGU minimales et mentions obligatoires servies par l'API.
- [ ] `pip-audit` + Dependabot + scan d'image en CI.
- [ ] README : le comparatif en tête, le schéma d'architecture, la thèse en trois paragraphes — **et la
      phrase sur R4 assumée** : *les agents servent l'interface conversationnelle et l'agent adverse, pas
      le calcul* (CDC §5, « le dire est plus impressionnant que le cacher »).

**Vérification indépendante du sous-lot comparatif** (sous-agent distinct) : **verdict JAUNE**, un
bug de typage trouvé et corrigé (`llm_seul.py`/`rag_vectoriel.py::evaluer_cas` étaient annotés
`LiteLLMRouter`, l'adaptateur concret, plutôt que `LLMRouter`, le port — contraire à « ports avant
adaptateurs » bien que sans impact à l'exécution), plus 6 fichiers de tests
(`tests/unit/test_baselines_*.py`, `tests/unit/test_rag_vectoriel.py`, `tests/eval/test_rapport.py`,
`tests/eval/test_poe_tasks_baselines.py`). **Risque signalé par la vérification, corrigé ensuite** :
`mesure.extraire_montant` ne gérait que l'espace (insécable fine) comme séparateur de milliers, pas
le point (convention européenne alternative) — `"31.388,70"` se lisait tronqué `31.388` au lieu de
`31388.70`. Corrigé par `_normaliser_montant` : le dernier séparateur de la chaîne n'est traité comme
décimal que s'il est suivi d'exactement 1 ou 2 chiffres (un montant en euros n'a jamais plus de deux
décimales) — tout séparateur antérieur, quel que soit son symbole, est un regroupement de milliers.
Limite assumée et documentée, non corrigée : `extraire_montant` prend toujours le premier nombre
trouvé dans la réponse, jamais forcément le bon si le LLM n'obéit pas à la consigne « uniquement le
montant » (`ResultatBaseline.reponse_brute` reste disponible pour l'audit manuel d'un `❌`).

---

## F — Front Angular : intégration du POC · ~3 semaines

**Arbitrages tranchés par Wassim (2026-09-16)** : les deux dettes backend sont payées **avant** F0
(pas de code front tant que CORS et le contrat SSE ne sont pas corrigés) ; **Tailwind** plutôt que
des tokens CSS maison (`ng new --style=tailwind`) ; **les six étapes F0→F5 enchaînées**, pas d'arrêt
après F4. F6 (durcissement/mise en ligne) reste hors périmètre initial, avec le `L8` backend.

**État de départ (constaté le 2026-09-16)** : `Devolu_front_source` est **vide** — branche `main`,
zéro commit, zéro fichier hors `.git`. Il n'existe donc **aucun composant existant à prendre comme
gabarit** : les conventions de ce lot sont à poser en F0/F1, et c'est la discipline du backend qui
sert de modèle (docstrings qui expliquent le *pourquoi*, vocabulaire métier en français, aucune
dépendance sans justification écrite).

**Outillage vérifié sur la machine** : Angular CLI **21.1.4**, Node **24.13.1**, npm **11.8.0**.
En v21 : `--standalone` par défaut, `--test-runner` **vitest** par défaut, `--zoneless` et
`--style=tailwind` disponibles en option, `--ai-config=claude` génère un `CLAUDE.md` d'atelier.

### Prérequis backend — deux dettes bloquantes, découvertes en préparant ce plan

- [ ] **CORS absent.** `create_app()` (`src/devolu/main.py`) n'installe aucun `CORSMiddleware` :
      aucune requête depuis `http://localhost:4200` n'atteindra l'API tant que ce n'est pas fait.
      **Bloquant absolu pour F0.** À ajouter en autorisant l'origine du serveur de dev, jamais `*`
      (une API sans état reste une API qu'on n'ouvre pas à tout le monde par défaut).
- [ ] **Le contrat SSE échappe à `openapi.json`.** `/v1/conversation` documente
      `application/json` avec un `"schema": {}` vide alors qu'il renvoie `text/event-stream` ;
      `QuestionOut` et `ResultatConversation` (`api/schemas/conversation.py`) n'apparaissent pas
      dans `components.schemas`, n'étant jamais passés en `response_model`. La garantie de
      **D11/ADR-011** (« toute rupture de contrat est un diff d'`openapi.json` en CI ») **ne couvre
      donc pas la partie conversationnelle** : le front devrait retaper ces types à la main, sans
      filet. À corriger côté backend (déclarer les schémas d'événements et le bon media type), ou
      à assumer explicitement comme un écart documenté.

### Conventions du lot (à figer en F0, avant la première feature)

- **Le front ne calcule rien.** Zéro arithmétique côté client : c'est la thèse du projet (le calcul
  est déterministe, serveur, tracé). Un total recalculé pour l'affichage la trahirait.
- **Les montants restent des chaînes du premier au dernier pixel.** Le backend sérialise chaque
  `Decimal` en chaîne JSON exacte (voir `api/schemas/sortie.py`) ; les convertir en `number` perdrait
  la précision silencieusement. Verrouillé par un type marqué (`type Montant = string & { readonly
  __montant: unique symbol }`) : une addition sur un `Montant` devient une **erreur de compilation**,
  pas une revue de code à faire.
- **Les quotes-parts sont des fractions textuelles** (`"3/8"`, jamais `0.375` — décision D4/ADR-004).
- **Chaque montant affiché porte sa provenance** : `LigneCalcul` → `article` → `article_version` →
  `url_source`. Un chiffre sans provenance ne s'affiche pas.
- **`mentions_legales` et `millesime_referentiel` sont affichés sur tout écran de résultat** — ils
  sont dans chaque réponse d'API pour cette raison.
- **Arborescence** : `core/` (singletons transverses), `domain/` (types dérivés du contrat),
  `features/` (une feature = une route paresseuse), `ui/` (design system présentationnel pur).

### F0 — Socle Angular et contrat d'API · ~3 j

- [ ] Échafaudage :
      `ng new devolu-front --standalone --zoneless --routing --style=css --test-runner=vitest
      --package-manager=npm --ai-config=claude --prefix=dv`
- [ ] `src/app/core/api/openapi.d.ts` — **généré**, jamais édité à la main : script npm
      `api:types` = `openapi-typescript ../Devolu_back_source/openapi.json -o src/app/core/api/openapi.d.ts`
      (outil nommé par **ADR-011**, ne pas en choisir un autre).
- [ ] `src/app/core/api/devolu-api.ts` — `DevolutionApi` : `simuler(requete: SimulationRequest):
      Observable<SimulationResponse>`, `devolution(...)`, `liquidation(...)`, `droits(...)`,
      `regles()`, `abattements(asOf)`, `bareme(code)`, `article(code)`. `inject(HttpClient)`,
      types **tirés d'`openapi.d.ts`**, jamais retapés.
- [ ] `src/app/core/api/probleme.interceptor.ts` — intercepteur fonctionnel qui traduit un
      `application/problem+json` (RFC 9457) en erreur typée `ProblemeDetail`, en distinguant les
      deux catégories que le backend sépare déjà : `configuration-non-geree` et `fait-manquant`
      (422, « aveu d'ignorance » — à présenter comme une information, jamais comme un échec) des
      vraies erreurs (5xx).
- [ ] `src/environments/` — `apiBaseUrl` (dev : `http://127.0.0.1:8000`).
- [ ] CI GitHub Actions : `npm ci`, lint, `vitest run`, `ng build`, **et la régénération du client**
      (`npm run api:types && git diff --exit-code`) — le miroir front de
      `tests/contract/test_openapi_stable.py`.

**Tests** — `api:types` régénéré ne produit aucun diff ; `DevolutionApi.simuler` appelée contre un
`HttpTestingController` envoie bien le corps attendu ; un 422 `problem+json` ressort en
`ProblemeDetail` typé, pas en `HttpErrorResponse` brute.

### F1 — Design system « héritage » · ~4 j

Registre visuel visé : **le document notarié, mais aéré et contemporain** — pas de skeuomorphisme
parcheminé. Filets fins, hiérarchie typographique nette, numérotation d'articles en marge.

- [ ] `ng new --style=tailwind` (tranché par Wassim, 2026-09-16) : `src/styles.css` déclare
      `@theme` (Tailwind v4, pas de `tailwind.config.js` séparé) — palette *ivoire/parchemin*
      (fonds), *encre profonde* (texte), **laiton vieilli** (accent, `#B08D57`-ish), vert sombre
      (validé), bordeaux sourd (alerte), exposée en tokens `--color-*`. Thème sombre = « encre sur
      nuit », mêmes tokens redéfinis sous `@media (prefers-color-scheme: dark)` — jamais de classe
      `dark:` posée à la main composant par composant, seule la palette change de valeur.
- [ ] Typographie : un **serif de titrage** (Fraunces / Newsreader / Spectral — l'acte, la
      tradition) + un **sans humaniste** pour formulaires et chiffres (Inter / Public Sans).
      `font-variant-numeric: tabular-nums` **obligatoire** partout où un montant s'aligne.
- [ ] Primitifs (standalone, `ChangeDetectionStrategy.OnPush`, `input()`/`output()` signaux) :
      `dv-bouton`, `dv-champ`, `dv-carte`, `dv-tableau`, `dv-badge-article`, `dv-mentions-legales`.
- [ ] `src/app/ui/montant.pipe.ts` — `MontantPipe` : `Montant` (chaîne) → `"31 388,70 €"` via
      `Intl.NumberFormat('fr-FR', {style:'currency', currency:'EUR'})` alimenté **par la chaîne**,
      jamais par un `number` intermédiaire. `QuotePartPipe` : `"3/8"` → fraction typographique.
- [ ] Route interne `/atelier` listant les primitifs (tenir lieu de Storybook sans la dépendance).

**Tests** — contraste AA vérifié sur les paires de tokens (clair et sombre) ; `MontantPipe` sur des
valeurs à précision piégeuse (`"0.10"`, `"1000000"`, `"31388.70"`) ; aucun primitif n'importe quoi
que ce soit de `features/` (test de dépendance).

### F2 — L'annuaire local : la promesse D5 rendue vraie côté front · ~2 j ⭐

C'est **l'étape qui porte la promesse du produit**, pas une commodité d'affichage : si elle est mal
faite, ADR-005 devient un vœu pieux.

- [ ] `src/app/core/annuaire/annuaire.store.ts` — **SignalStore `@ngrx/signals`** (nommé
      explicitement par ADR-005) : `{ ref → prenom }`, persistance `sessionStorage` uniquement,
      jamais envoyée nulle part. Signatures : `nommer(ref, prenom)`, `prenom(ref): Signal<string>`,
      `oublierTout()`.
- [ ] `src/app/core/annuaire/ref.factory.ts` — `nouvelleRef(prefixe: 'p'|'bien'|'don'|'legs'|
      'contrat'|'prime'): Ref`, garantissant `^[a-z][a-z0-9_]*$` (**`REF_PATTERN`**, durci côté
      backend le 2026-09-16 : un ref non conforme est désormais rejeté en 422). Une ref n'est
      **jamais** dérivée du prénom saisi.
- [ ] `src/app/core/annuaire/nom.pipe.ts` — ré-hydrate `ref` → prénom **à l'affichage seulement**.

**Tests** — ⭐ **le test-clé du lot** : un intercepteur de test inspecte **toutes** les requêtes
sortantes de la suite et **échoue si un prénom présent dans l'annuaire apparaît** dans une URL, un
en-tête ou un corps. C'est le miroir front de `tests/security/test_aucune_donnee_nominative.py`.
Plus : `nouvelleRef` respecte `REF_PATTERN` sur 1 000 tirages ; l'annuaire ne survit pas à la
fermeture d'onglet (`sessionStorage`, pas `localStorage`).

### F3 — Saisie du cas et arbre familial · ~5 j

- [ ] `features/cas/` — formulaire en signaux (typé sur `SimulationRequest` généré) : personnes,
      liens (enfant / conjoint / PACS), biens (dont démembrement), donations, legs, contrats
      d'assurance-vie et primes.
- [ ] `features/cas/arbre/arbre-familial.ts` — **la pièce maîtresse visuelle** : SVG rendu par
      Angular (`@for` sur des nœuds positionnés), coordonnées calculées par **`d3-hierarchy`**
      (layout seul, aucune manipulation du DOM par d3 — Angular reste propriétaire du rendu).
      Doit rendre lisible la **représentation** (souches, degrés) : c'est ce que les cas 03 et 04
      montrent et ce qu'aucun simulateur gratuit ne sait afficher.
- [ ] Validation client **miroir** du schéma (refus d'un ref non conforme avant l'aller-retour),
      sans jamais dupliquer une règle *de calcul*.

**Tests** — les **9 cas de référence** (`eval/cases/*.json` du backend, copiés en fixtures)
produisent un `SimulationRequest` valide. ⚠️ **Piège connu, et corrigé ici (2026-09-16)** : une
version antérieure de cette note affirmait que le jeu de référence utilise `age_a_la_reference` /
`age_usufruitier_a_la_reference` et que l'API attend `date_naissance` / `age_usufruitier` — comme
si le premier se convertissait dans le second. **C'est faux**, vérifié directement contre
`tests/integration/test_simulation_endpoint.py::_entree_brute` : `age_a_la_reference` est
**supprimé**, purement et simplement (`personne.pop(...)`), `date_naissance` reste `null`/absent —
il n'y a aucune conversion. Seul `age_usufruitier_a_la_reference` est **renommé**
`age_usufruitier` dans un `demembrement`, même valeur, seule la clé change. Appliquer exactement
cette transformation, pas la version « conversion » décrite par erreur ci-dessus initialement.

### F4 — Résultat et sous-graphe de preuve (UC-04) · ~4 j ⭐

**L'écran signature du produit** (CDC, UC-04) : ce qui distingue Dévolu d'un simulateur gratuit.

- [ ] `features/resultat/` — droits par héritier, masse civile, assiette fiscale, total ; quotes-parts
      en fractions exactes ; `avertissement` affiché en clair quand le backend dégrade
      (`ConfigurationNonGeree`/`FaitManquant`) — **jamais masqué**.
- [ ] `features/resultat/preuve/` — **chaque montant est cliquable** et déplie ses `LigneCalcul` :
      libellé, opération, détail du calcul, article, version de l'article, lien Légifrance.
- [ ] Bandeau permanent : `millesime_referentiel` + `mentions_legales.texte`.

**Tests** — le cas 01 affiche **31 388,70 €** et `0 €` pour le conjoint (exonération, CGI
art. 796-0 bis) ; **aucun montant rendu sans provenance** (test structurel sur le composant) ;
un cas renvoyant `avertissement` non nul l'affiche bien.

### F5 — Conversation LangGraph en SSE (P6) · ~4 j

- [ ] `src/app/core/api/sse-conversation.ts` — ⚠️ **`EventSource` est inutilisable** (il ne fait que
      du GET ; nos deux routes sont en POST) : client maison `fetch()` + `ReadableStream`, découpage
      des événements sur `\n\n`, **tolérant au fractionnement en plusieurs chunks réseau**.
      Signature : `ouvrir(requete): Observable<EvenementConversation>`,
      `repondre(sessionId, reponse): Observable<EvenementConversation>`.
- [ ] Types d'événements `session` | `question` | `resultat` | `erreur` — **à écrire à la main tant
      que la dette backend ci-dessus n'est pas payée**, avec un commentaire qui dit pourquoi.
- [ ] `features/conversation/` — fil de discussion : question de l'agent (formulée par Gemini),
      champ de réponse, reprise via `/repondre`, rendu du `rapport` final et des `avertissements`.

**Tests** — parsing SSE sur un flux **fractionné arbitrairement** (le cas qui casse les parseurs
naïfs) ; un événement `erreur` s'affiche comme tel et n'interrompt pas l'application ; une session
expirée (404) est présentée comme telle, pas comme une panne.

### F6 — Durcissement et mise en ligne · hors périmètre initial

Budgets de bundle, Lighthouse (perf/a11y), build de production, déploiement statique. À traiter avec
le `L8 durcissement` du backend, une fois la cible d'hébergement tranchée.

### Choix structurants du lot front

| Choix | Nature | Coût du retour en arrière |
|---|---|---|
| `openapi-typescript` comme source des types (ADR-011) | **Engageant** | Élevé — change la façon d'appeler l'API partout |
| SignalStore `@ngrx/signals` pour l'annuaire (ADR-005) | **Engageant** | Moyen — mais c'est le contrat de confidentialité |
| Zoneless + signaux partout (pas de Zone.js) | **Engageant** | Élevé — mais c'est la direction d'Angular |
| Le front ne calcule rien | **Engageant** | Nul techniquement, fatal pour la thèse si trahi |
| Montants en chaînes marquées (`Montant`) | **Engageant** | Faible, et détecté à la compilation |
| Palette, typographie (tokens `@theme` Tailwind) | Réversible | Nul |
| `d3-hierarchy` pour le layout de l'arbre | Réversible | Faible — layout isolé derrière un composant |
| Tailwind plutôt que CSS maison (tranché 2026-09-16) | Réversible | Faible en F1, croissant ensuite |

### Risques connus

| Risque | Traitement |
|---|---|
| **CORS absent côté backend** | Bloquant : à corriger avant la première requête réelle (prérequis ci-dessus) |
| **Contrat SSE hors OpenAPI** | Types d'événements écrits à la main, sans filet CI — ou dette backend payée d'abord |
| SSE en POST → pas d'`EventSource` | Client `fetch` + `ReadableStream`, testé sur flux fractionné |
| `Decimal` en chaîne converti en `number` | Type marqué `Montant` : l'arithmétique ne compile pas |
| `REF_PATTERN` strict (422) | `nouvelleRef` garantit le motif ; validation avant envoi |
| Aucun gabarit existant dans le dépôt | Conventions figées en F0/F1 **avant** la première feature |

---

## 4. Ordre de dépendance

```
L0 ──┬── L1 (jeu de référence — juridique, à démarrer en parallèle dès le jour 1)
     └── L2 ── L3 ── L4 ⭐ ── L5 ⭐⭐ ── L6 ── L7 ── L8
```

`L1` avance en parallèle de `L0`–`L3` : c'est de la lecture de textes, pas du code.
**`L5` est le point de non-retour** : 15/15 au centime sans LLM, ou le reste n'est que du vernis.

Pour le POC, la même chaîne se lit ainsi — Neo4j est déplacé après les résolveurs (décision **Q4**) :

```
P0 ──┬── P1 (les 9 cas — juridique, dès le jour 1, en parallèle)
     └── P2 ── P3 ── P4 ⭐ ── P5 ── P6
```

**`P4` est le point de non-retour du POC** : 9/9 au centime sans LLM.

---

## 5. Points de rupture connus

| Rupture | Lot | Traitement |
|---|---|---|
| `apoc.graph.fromData` ne permet pas `MATCH` sur chemin variable | L2 | **D1** : traversée en Python pur. La promesse « rien n'est persisté » en sort renforcée, pas affaiblie. |
| Aller-retour Neo4j incompatible avec < 1,5 s p95 et avec R4 | L3/L6 | **D2** : snapshot immuable en mémoire, Neo4j hors chemin chaud. |
| Masse civile (art. 922) ≠ assiette fiscale (art. 784), confondues au CDC | L5 | **D6** : deux objets distincts produits par R2. |
| Le rappel fiscal consomme peut-être aussi les tranches (art. 784 al. 3) | L1 → L5 | **À trancher en L1, texte en main.** Impacte directement les cas 05 et 07. |
| Option du conjoint (art. 757) non décidable par le moteur | L4 | **D7** : entrée explicite, sinon les deux branches sont retournées. |
| Le checkpoint Redis contiendrait les prénoms | L0/L7 | **D5** : les prénoms ne quittent pas le navigateur ; l'API refuse le champ. |
| `GET /v1/explications/{id}` recrée de l'état serveur | L6 | Explication **en ligne** dans la réponse par défaut ; Redis à TTL court seulement pour le partage. |
| `POST /v1/export/pdf` (UC-07) | — | **Hors périmètre portfolio** (extension SaaS, CDC §1.5). Non implémenté. |
| `make` inexistant sur Windows | L0 | `poethepoet`. |

---

## 6. Écarts assumés par rapport au cahier des charges

1. **Graphe familial en Python, pas dans Neo4j** (D1) — correction d'un blocage technique, pas un repli.
2. **Référentiel en snapshot mémoire** (D2) — Neo4j reste l'autorité et la surface d'exploration.
3. **Détection déterministe pour l'agent adverse** (D8), au lieu du « LLM : Oui » du CDC §2.6.
4. **Prénoms jamais transmis** (D5) — renforcement de la promesse §1.6, au prix d'un champ d'API en moins.
5. **Explication renvoyée en ligne** plutôt que stockée sous un identifiant.
6. **UC-07 (export PDF) non traité** — conforme au périmètre portfolio du CDC §1.5.

---

## 7. Les six questions ouvertes, et la décision retenue pour chacune

Elles sont tranchées ici. Chaque décision est réversible au prix indiqué ; aucune n'attend de réponse.

### Q1 · Budget d'infrastructure — *tranché par toi*

**Question** : les 45-60 €/mois du CDC (Cloud Run + VM GCE + Vertex AI), ou 0 € ?
**Décision : 0 €, sans GCP.** Neo4j Community et Redis en conteneurs locaux, Gemini par clé Google AI
Studio gratuite via LiteLLM, CI GitHub Actions, secrets en `.env`. Détail complet en **§0 bis**.
*Coût d'un retour en arrière : faible — le `Dockerfile` et `pydantic-settings` rendent la bascule
vers un hébergement payant purement configurationnelle.*

### Q2 · Qui produit les cas de référence ?

**Question** : le jeu de référence est le point de non-retour du projet, et c'est du travail juridique.
**Décision : je produis tout, tu vérifies l'échantillon le moins coûteux.** Concrètement :
- le jeu du POC passe de 15 à **9 cas** (§0 ter), ce qui divise par deux l'effort de vérification ;
- pour chacun, je rédige le **calcul complet article par article** dans `eval/cases/<id>.md`, à côté du
  JSON — la feuille de calcul est versionnée au même titre que le résultat attendu ;
- **aucun cas n'entre dans `cases/` sans cette feuille** ; un cas dont je ne suis pas certain est marqué
  `statut: a_verifier` et **ne compte pas** dans le score de `poe eval` tant qu'il n'est pas confirmé ;
- ta part se limite aux cas `01`, `02` et `03` passés dans deux simulateurs gratuits en ligne : c'est
  l'oracle de calibration du CDC §2.9, et cela prend une trentaine de minutes.
*Coût d'un retour en arrière : nul, c'est une méthode de travail.*

### Q3 · Le millésime, et l'article 788 III bis

**Question** : le CDC signale lui-même que deux sources se contredisent sur l'abattement des beaux-enfants,
et sa note finale impose de tout revérifier sur Légifrance.
**Décision : un millésime unique `2026-09-15`** pour tout le POC, inscrit dans `referentiel/` et renvoyé
dans chaque réponse d'API. **Aucun montant du CDC n'est repris tel quel** : chaque abattement, chaque
tranche et chaque date d'effet est revérifié sur le texte promulgué en P1. Pour l'art. 788 III bis
précisément : s'il se confirme, il entre au référentiel avec sa citation et le cas `12` est calculé ;
s'il ne se confirme pas, **le cas `12` devient une `configuration_non_geree`** — le produit avoue son
ignorance au lieu de trancher, ce qui est exactement sa promesse. Dans les deux cas, la contradiction entre
les deux sources est documentée dans le README : c'est l'argument d'ouverture du projet.
*Coût d'un retour en arrière : nul — c'est une donnée YAML, jamais du code.*

### Q4 · Neo4j est-il encore justifié après D1 et D2 ?

**Question** : le graphe familial part en Python (D1), le référentiel part en mémoire (D2) — il reste
~60 articles dans Neo4j, hors du chemin de calcul.
**Décision : on le garde, et on l'assume** — mais **il arrive en P5, après les résolveurs**, pas avant.
Trois usages réels le justifient, tous côté référentiel : le **sous-graphe de preuve** (UC-04, l'écran
signature du produit), la **requête inverse** « quelles règles changent si cet article est modifié », et
l'**explorateur public** (UC-08, après le POC). Le mettre après P4 fait gagner une semaine de délai
jusqu'au premier résultat démontrable, sans rien coûter : le port `ReferentielReader` a déjà deux
implémentations prévues, et c'est la même suite de tests qui les valide.
*Coût d'un retour en arrière : faible et borné à `adapters/neo4j/` — c'est précisément pourquoi le port
existe.*

### Q5 · Les prénoms ne quittent-ils jamais le navigateur (D5) ?

**Question** : cela impose au front de tenir la table `ref → prénom` et de ne jamais l'envoyer.
**Décision : oui, adopté, et c'est maintenant un choix de sécurité et pas seulement de confidentialité.**
Avec le palier Gemini gratuit — dont les contenus soumis peuvent être réutilisés — c'est ce qui rend
l'usage sain : un prompt ne contient que des `ref`, des montants et des codes d'article. La promesse
« aucune donnée dans les prompts » du CDC §1.6 devient vraie par construction, et le test exigé se réduit
à une validation de schéma (`extra="forbid"`, champ `alias` absent).
*Engageant : c'est le contrat d'API, à figer avant la première ligne du front.*

### Q6 · Dans quel ordre livrer ?

**Question** : moteur d'abord, ou API debout tôt sur un moteur incomplet ?
**Décision : moteur d'abord — `P0 → P4`.** Le premier jalon démontrable est un notebook plus le rapport
`poe eval` à **9/9 au centime, sans aucun LLM** ; l'API et Neo4j suivent en P5. Motif : c'est la thèse du
projet, et une API branchée sur un moteur faux ne démontre rien. Contrepartie acceptée : rien n'est
visible dans un navigateur avant la fin de P5.
*Réversible, mais le faire dans l'autre sens coûterait une réécriture des schémas d'API.*

---

## 8. Estimation

### POC — la cible immédiate

| Phase | Durée (~13 h/semaine) |
|---|---|
| P0 socle 0 € | 3 j |
| P1 les 9 cas de référence ⚠️ | 1 sem. |
| P2 noyau de domaine | 1 sem. |
| P3 référentiel YAML + snapshot | 3 j |
| **P4 R1 + R2 + R3 ⭐** | **2 sem.** |
| P5 API + Neo4j + sous-graphe de preuve | 1 sem. |
| P6 LangGraph minimal + comparatif | 1,5 sem. |
| **Total POC** | **~6 semaines** |

Jalons visibles : **fin P2** un notebook résout une famille à trois souches ; **fin P4** les 9 cas au
centime sans LLM — c'est le moment où la thèse est validée ; **fin P5** une URL locale qui répond ;
**fin P6** le tableau comparatif, qui est le livrable le plus important du projet pour un recruteur.

### Le reste, après le POC

| Lot restant | Durée |
|---|---|
| L1 compléments (cas 07, 11, 13, 14, 15) | 0,5 sem. |
| L4 compléments (ordres 2 à 4, fente) | 1 sem. |
| L6 R4 scénarios (UC-05) + explorateur public (UC-08) | 1 sem. |
| L7 compléments (optimizer, rédacteur, SSE, Langfuse) | 1 sem. |
| L8 durcissement et mise en ligne | 1 sem. |
| **Total pour rejoindre le périmètre portfolio complet** | **~4,5 semaines** |

Soit **~10,5 semaines** de backend au total, contre 8 à la roadmap du CDC. L'écart tient à deux endroits,
et il est assumé : P1 est de la lecture juridique et non du code, et le couple rappel fiscal /
assurance-vie vaut à lui seul les deux semaines de P4. **Ne jamais rogner sur P1 ni sur P4** : ce sont les
deux phases qui portent la valeur du projet.
