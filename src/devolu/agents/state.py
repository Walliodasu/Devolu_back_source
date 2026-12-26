"""`SimulationState` — l'état porté par le graphe LangGraph (`agents/graph.py`).

Périmètre P6 (voir `.claude/TODO.md`, §0 ter) : le CDC §2.6 ne fixe pas de schéma
d'état exploitable tel quel (aucun champ n'y est typé), le graphe minimal du POC (élicitation,
agent adverse, citateur — pas d'optimiseur) définit donc le sien, dérivé des nœuds réellement
implémentés plutôt que d'un schéma générique repris sans vérification.

**Contrainte de sérialisation, pas seulement de style, et plus sévère qu'il n'y paraît** : le
checkpointer (Redis, TTL 2 h — voir `adapters/redis/checkpoints.py`) doit pouvoir écrire cet état
après **chaque** nœud, pas seulement autour d'un `interrupt()`. Trois pièges trouvés en construisant
ce module, chacun vérifié par un test réel contre Redis
(`tests/integration/test_interrupt_resume.py`) :

1. `domain.case.models.FamilyGraph` ne se sérialise pas telle quelle (son champ `personnes` devient
   un `MappingProxyType` après `__post_init__`) : `case` est donc la représentation pydantic déjà
   utilisée à la frontière HTTP (`api.schemas.entree.SimulationRequest`), et chaque nœud reconstruit
   `FamilyGraph` à la demande via `family_graph_de` ci-dessous.
2. `Devolution` (et `DevolutionVariante`, `HeritierDevolution`) portent des `Fraction`
   (décision D4), non supportées : l'état ne garde donc jamais `Devolution`, chaque nœud qui en a
   besoin rappelle `resoudre_devolution` (quelques microsecondes, jamais le goulot).
3. **Le plus insidieux** : le sérialiseur JSON de `langgraph-checkpoint-redis` (nécessaire à
   l'indexation RediSearch, voir `adapters/redis/checkpoints.py`) encode un `Decimal` nu — qu'il
   soit dans un modèle pydantic ou un `dataclass` — en `{"kwargs": {}}`, qui se relit en
   `Decimal("0")` : **une perte de données silencieuse**, jamais une exception, découverte en
   vérifiant le montant final d'un cas après un aller-retour Redis réel plutôt qu'en supposant que
   « ça doit marcher comme avec `MemorySaver` ». Conséquence stricte : **aucun `Decimal` nu ne doit
   jamais atteindre l'état** — `case` transite en `.model_dump(mode="json")` (Decimal → `str` avant
   même que le sérialiseur ne le voie), et `Liquidation`/`Fiscalite` transitent via
   `liquidation_vers_json`/`fiscalite_vers_json` ci-dessous, jamais comme objets nus.

Deux faits, et deux seulement, déclenchent une boucle `adversary → elicitor` avec ré-injection de
la réponse dans `case` : `option_conjoint` (l'option de l'art. 757 n'est jamais devinée, décision
D7) et `age_usufruitier` (le barème de l'art. 669 ne peut être appliqué sans lui). Les autres
constats de l'agent adverse (absence de donation, de contrat d'assurance-vie, de régime
matrimonial, de descendance renseignée pour un prédécédé) sont posés une fois puis actés dans le
rapport final, sans tentative de reconstituer une donnée structurée à partir d'une réponse en
langage libre — voir la docstring de `agents/nodes/adversary.py` pour la justification.

`case` ne contient jamais de prénom (décision D5) : l'état entier peut donc transiter par Redis
sans rouvrir la promesse « aucune donnée nominative »."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal, TypedDict

from devolu.api.converters import construire_family_graph
from devolu.api.schemas.entree import SimulationRequest
from devolu.domain.case.models import FamilyGraph
from devolu.domain.resolvers.r1_devolution import OptionConjoint
from devolu.domain.resolvers.r2_liquidation import Liquidation, MasseCivile
from devolu.domain.resolvers.r3_fiscalite import DroitsHeritier, Fiscalite
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref

OrigineQuestion = Literal["elicitor", "adversary"]

# Seuls types applicatifs qu'un checkpointer (Redis ou DynamoDB) accepte de relire.
MODULES_AUTORISES: list[tuple[str, ...]] = [
    ("devolu.agents.state", "Question"),
    ("devolu.agents.state", "EchangeElicitation"),
    ("devolu.api.schemas.entree",),
    ("devolu.domain.trace", "LigneCalcul"),
    ("devolu.domain.resolvers.r2_liquidation", "Liquidation"),
    ("devolu.domain.resolvers.r2_liquidation", "MasseCivile"),
    ("devolu.domain.resolvers.r3_fiscalite", "Fiscalite"),
    ("devolu.domain.resolvers.r3_fiscalite", "DroitsHeritier"),
]


@dataclass(frozen=True, slots=True)
class Question:
    """Une question posée à l'utilisateur. `code` identifie le fait qu'elle vise (même
    vocabulaire que `FaitManquant.code` pour les questions d'élicitation) ; `texte` est la seule
    partie produite par le LLM — le choix de poser la question, lui, est déterministe."""

    code: str
    texte: str
    fondement_article: str
    origine: OrigineQuestion


@dataclass(frozen=True, slots=True)
class EchangeElicitation:
    """Une question posée et la réponse brute reçue — conservé pour que le rédacteur
    (`agents/nodes/redactor.py`) puisse citer les précisions apportées par l'utilisateur, jamais
    pour ré-exploiter la réponse ailleurs qu'au point qui l'a demandée."""

    question: Question
    reponse: str


class SimulationState(TypedDict, total=False):
    # Entrée, fixée à l'ouverture de la conversation — jamais réécrite après coup, sauf `case`
    # quand une réponse d'élicitation y est repliée (voir `nodes/elicitor.py`). Toujours un `dict`
    # JSON-safe (`SimulationRequest.model_dump(mode="json")`), jamais l'instance pydantic elle-même
    # (voir le point 3 de la docstring du module) — passer par `case_de` pour la relire typée.
    case: dict[str, Any]
    defunt: Ref
    as_of: date

    # `None` tant que l'option du conjoint (art. 757, décision D7) n'est ni fournie en entrée ni
    # élicitée — distinct de `"sans_objet"`/`"non_exercee"` (des valeurs *connues*, pas une absence
    # d'information).
    option_conjoint: OptionConjoint | None

    # Résultat des résolveurs — jamais `Devolution` (voir la docstring du module) : chaque nœud qui
    # en a besoin la recalcule lui-même à partir de `case`/`option_conjoint`. `Liquidation` et
    # `Fiscalite` transitent en dict JSON-safe (voir `liquidation_vers_json`/`fiscalite_vers_json`),
    # jamais comme objets nus — passer par `liquidation_de`/`fiscalite_de` pour les relire typés.
    liquidation: dict[str, Any] | None
    fiscalite: dict[str, Any] | None
    avertissements: tuple[str, ...]

    # Élicitation et agent adverse.
    historique_elicitation: tuple[EchangeElicitation, ...]
    iterations_elicitor: int
    iterations_adversary: int
    alertes_posees: tuple[str, ...]  # codes déjà relancés par l'agent adverse (zéro répétition)

    # Rédaction et citation.
    brouillon: str | None
    rapport_final: str | None
    iterations_citator: int

    termine: bool


def _deballer(valeur: object) -> object:
    """Retire récursivement l'enveloppe `{"lc", "type": "constructor", "id": [...], "kwargs":
    {...}}` que LangGraph applique à un modèle pydantic ou un `dataclass` imbriqué s'il en
    subsistait un dans l'état (voir la docstring du module) — filet de sécurité : tant que
    `case`/`liquidation`/`fiscalite` ne transitent qu'en dict JSON-safe, cette enveloppe ne devrait
    plus jamais apparaître, mais la garder coûte peu et documente le piège pour la suite."""
    if isinstance(valeur, dict):
        if valeur.get("type") == "constructor" and "kwargs" in valeur:
            return _deballer(valeur["kwargs"])
        return {cle: _deballer(v) for cle, v in valeur.items()}
    if isinstance(valeur, list):
        return [_deballer(v) for v in valeur]
    return valeur


def case_de(state: SimulationState) -> SimulationRequest:
    """Reconstruit `SimulationRequest` à partir de `state["case"]` (un dict JSON-safe, voir la
    docstring du module) — `model_validate` convertit lui-même les chaînes ISO/`Decimal` en types
    natifs, exactement comme pour une requête HTTP entrante."""
    return SimulationRequest.model_validate(_deballer(state["case"]))


def case_vers_json(case: SimulationRequest) -> dict[str, Any]:
    """Le seul point d'écriture de `state["case"]` — voir la docstring du module, point 3 : ne
    jamais stocker l'instance pydantic elle-même, toujours ce dict."""
    return case.model_dump(mode="json")


def family_graph_de(state: SimulationState) -> FamilyGraph:
    """Reconstruit `FamilyGraph` à partir de `state["case"]` — point de passage unique pour tous
    les nœuds qui n'ont besoin que de le lire (voir `case_de` pour la normalisation, nécessaire à
    ceux qui doivent aussi le modifier, comme `agents/nodes/elicitor.py`)."""
    return construire_family_graph(case_de(state))


def as_of_de(state: SimulationState) -> date:
    """`state["as_of"]` revient comme une chaîne ISO, pas comme un `date`, après un aller-retour
    par `RedisSaver` (même cause que `case_de` : la sérialisation Redis passe par du JSON, pas par
    l'extension de type utilisée en mémoire) — à normaliser partout où un nœud le lit directement
    plutôt que de le laisser transiter par un modèle pydantic, qui le validerait de lui-même."""
    valeur = state["as_of"]
    return date.fromisoformat(valeur) if isinstance(valeur, str) else valeur


def _ligne_vers_json(ligne: LigneCalcul) -> dict[str, Any]:
    return {
        "libelle": ligne.libelle,
        "montant": str(ligne.montant),
        "operation": ligne.operation,
        "article": ligne.article,
        "article_version": ligne.article_version.isoformat(),
        "detail": ligne.detail,
        "url_source": ligne.url_source,
    }


def _ligne_depuis_json(donnee: dict[str, Any]) -> LigneCalcul:
    return LigneCalcul(
        libelle=donnee["libelle"],
        montant=Decimal(donnee["montant"]),
        operation=donnee["operation"],
        article=donnee["article"],
        article_version=date.fromisoformat(donnee["article_version"]),
        detail=donnee["detail"],
        url_source=donnee.get("url_source"),
    )


def liquidation_vers_json(liquidation: Liquidation) -> dict[str, Any]:
    """Le seul point d'écriture de `state["liquidation"]` — chaque `Decimal` est stringifié ici,
    avant que le sérialiseur du checkpointer ne puisse jamais en voir un nu (voir la docstring du
    module, point 3)."""
    masse = liquidation.masse_civile
    return {
        "masse_civile": {
            "actif_net": str(masse.actif_net),
            "donations_reunies": str(masse.donations_reunies),
            "total": str(masse.total),
            "lignes": [_ligne_vers_json(ligne) for ligne in masse.lignes],
        },
        "masse_partageable": str(liquidation.masse_partageable),
        "parts_brutes": {ref: str(montant) for ref, montant in liquidation.parts_brutes.items()},
        "lignes": [_ligne_vers_json(ligne) for ligne in liquidation.lignes],
    }


def _liquidation_depuis_json(donnee: dict[str, Any]) -> Liquidation:
    masse = donnee["masse_civile"]
    return Liquidation(
        masse_civile=MasseCivile(
            actif_net=Decimal(masse["actif_net"]),
            donations_reunies=Decimal(masse["donations_reunies"]),
            total=Decimal(masse["total"]),
            lignes=tuple(_ligne_depuis_json(ligne) for ligne in masse["lignes"]),
        ),
        masse_partageable=Decimal(donnee["masse_partageable"]),
        parts_brutes={ref: Decimal(montant) for ref, montant in donnee["parts_brutes"].items()},
        lignes=tuple(_ligne_depuis_json(ligne) for ligne in donnee["lignes"]),
    )


def liquidation_de(state: SimulationState) -> Liquidation | None:
    donnee = state.get("liquidation")
    return _liquidation_depuis_json(donnee) if donnee is not None else None


def fiscalite_vers_json(fiscalite: Fiscalite) -> dict[str, Any]:
    """Le seul point d'écriture de `state["fiscalite"]` — voir `liquidation_vers_json`, même
    logique."""
    return {
        "assiette_fiscale": str(fiscalite.assiette_fiscale),
        "par_heritier": [
            {
                "heritier_ref": droits.heritier_ref,
                "lien_parente": droits.lien_parente,
                "part_brute": str(droits.part_brute),
                "abattement_residuel": str(droits.abattement_residuel),
                "part_taxable": str(droits.part_taxable),
                "droits_dus": str(droits.droits_dus),
                "lignes": [_ligne_vers_json(ligne) for ligne in droits.lignes],
            }
            for droits in fiscalite.par_heritier
        ],
        "total": str(fiscalite.total),
        "lignes": [_ligne_vers_json(ligne) for ligne in fiscalite.lignes],
    }


def _fiscalite_depuis_json(donnee: dict[str, Any]) -> Fiscalite:
    return Fiscalite(
        assiette_fiscale=Decimal(donnee["assiette_fiscale"]),
        par_heritier=tuple(
            DroitsHeritier(
                heritier_ref=droits["heritier_ref"],
                lien_parente=droits["lien_parente"],
                part_brute=Decimal(droits["part_brute"]),
                abattement_residuel=Decimal(droits["abattement_residuel"]),
                part_taxable=Decimal(droits["part_taxable"]),
                droits_dus=Decimal(droits["droits_dus"]),
                lignes=tuple(_ligne_depuis_json(ligne) for ligne in droits["lignes"]),
            )
            for droits in donnee["par_heritier"]
        ),
        total=Decimal(donnee["total"]),
        lignes=tuple(_ligne_depuis_json(ligne) for ligne in donnee["lignes"]),
    )


def fiscalite_de(state: SimulationState) -> Fiscalite | None:
    donnee = state.get("fiscalite")
    return _fiscalite_depuis_json(donnee) if donnee is not None else None


def etat_initial(
    case: SimulationRequest, defunt: Ref, as_of: date, option_conjoint: OptionConjoint | None
) -> SimulationState:
    """Construit l'état de départ d'une conversation — le seul point d'entrée qui en fixe la
    forme, pour qu'`agents/graph.py` n'ait jamais à deviner quels champs sont déjà présents."""
    return SimulationState(
        case=case_vers_json(case),
        defunt=defunt,
        as_of=as_of,
        option_conjoint=option_conjoint,
        liquidation=None,
        fiscalite=None,
        avertissements=(),
        historique_elicitation=(),
        iterations_elicitor=0,
        iterations_adversary=0,
        alertes_posees=(),
        brouillon=None,
        rapport_final=None,
        iterations_citator=0,
        termine=False,
    )
