"""L'agent adverse — détection déterministe (décision D8, ADR-008).

Écart assumé vs CDC §2.6, qui marque cet agent « LLM : Oui » pour la détection elle-même : ici, la
liste des constats est fixée en Python, jamais laissée au jugement d'un modèle. Le LLM
(`formuler_relance` ci-dessous, seule fonction qui l'appelle) n'intervient que pour formuler la
relance en français à partir d'un `Constat` déjà posé.

Deux catégories de constat, jamais confondues :
- **bloquants** (`bloquant=True`) : la donnée manquante empêcherait un résolveur d'aboutir (un
  bien commun sans régime matrimonial, un démembrement sans âge d'usufruitier — les deux mêmes
  faits que R2 lève lui-même en `FaitManquant`, détectés ici *avant* d'appeler les résolveurs pour
  ne jamais les laisser planter en aval) et pour lesquels une réponse peut être repliée dans `case`
  puis rejouée (`agents/nodes/elicitor.py`, boucle `adversary → elicitor`) ;
- **de silence** (`bloquant=False`) : rien n'empêche le calcul, mais l'absence totale d'une
  catégorie de donnée (aucune donation, aucun contrat d'assurance-vie, une souche dont l'auteur est
  décédé sans aucune descendance renseignée) est le genre d'omission qu'un professionnel
  demanderait à confirmer. Posés une seule fois, actés dans le rapport final
  (`agents/nodes/redactor.py`), sans tentative de transformer une réponse en langage libre en
  `Donation`/`Contrat` structuré — ce serait de l'extraction d'entités non bornée, hors du
  périmètre P6 (voir `.claude/TODO.md`, §0 ter).

`Constat.contexte` ne porte que des fragments dynamiques (`Ref`, code d'article) — jamais une
phrase déjà composée : c'est `formuler_relance` qui les assemble, après les avoir fait passer par
`adapters.llm.guards.valider_valeurs` un par un, jamais le résultat déjà assemblé (voir la
docstring de ce module).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from langgraph.types import interrupt

from devolu.agents.state import EchangeElicitation, Question, SimulationState, family_graph_de
from devolu.domain.case.models import FamilyGraph
from devolu.domain.case.traversals import representants, souches
from devolu.domain.values import Ref
from devolu.ports.llm import LLMRouter

MAX_ITERATIONS = 2

_ARTICLE_DONATIONS = "CGI art. 784"
_ARTICLE_ASSURANCE_VIE = "CGI art. 990 I"
_ARTICLE_REGIME = "C. civ. art. 1401"
_ARTICLE_USUFRUIT = "CGI art. 669"
_ARTICLE_REPRESENTATION = "C. civ. art. 751, 753"


@dataclass(frozen=True, slots=True)
class Constat:
    code: str
    fondement_article: str
    bloquant: bool
    contexte: dict[str, str] = field(default_factory=dict)


def detecter(case: FamilyGraph, defunt: Ref) -> list[Constat]:
    """Liste des constats, dans un ordre déterministe (les biens d'abord triés par référence, puis
    les constats de silence dans l'ordre où `.claude/TODO.md` les énumère) — jamais dépendant de
    l'ordre d'itération d'un dict."""
    constats: list[Constat] = []

    for bien in sorted(case.biens, key=lambda b: b.ref):
        if bien.proprietaire != defunt:
            continue
        if bien.propre_ou_commun == "commun" and case.conjoint_de(defunt) is None:
            constats.append(
                Constat(
                    code="regime_matrimonial",
                    fondement_article=_ARTICLE_REGIME,
                    bloquant=True,
                    contexte={"bien": bien.ref, "defunt": defunt},
                )
            )
        demembrement = bien.demembrement
        if (
            demembrement is not None
            and demembrement.role_defunt == "nu_proprietaire"
            and demembrement.age_usufruitier is None
        ):
            constats.append(
                Constat(
                    code="age_usufruitier",
                    fondement_article=_ARTICLE_USUFRUIT,
                    bloquant=True,
                    contexte={"bien": bien.ref, "defunt": defunt},
                )
            )

    if not case.donations:
        constats.append(
            Constat(
                code="aucune_donation",
                fondement_article=_ARTICLE_DONATIONS,
                bloquant=False,
                contexte={"defunt": defunt},
            )
        )
    if not case.contrats:
        constats.append(
            Constat(
                code="aucun_contrat_assurance_vie",
                fondement_article=_ARTICLE_ASSURANCE_VIE,
                bloquant=False,
                contexte={"defunt": defunt},
            )
        )
    for souche in souches(case, defunt):
        personne = case.personnes.get(souche.auteur)
        if personne is not None and not personne.vivant and not representants(case, souche.auteur):
            constats.append(
                Constat(
                    code="souche_sans_descendance",
                    fondement_article=_ARTICLE_REPRESENTATION,
                    bloquant=False,
                    contexte={"auteur": souche.auteur},
                )
            )

    return constats


_GABARITS_FAIT: dict[str, str] = {
    "regime_matrimonial": (
        "le bien {bien} est déclaré commun mais aucun régime matrimonial n'est enregistré pour "
        "{defunt}"
    ),
    "age_usufruitier": (
        "le bien {bien} est démembré, {defunt} nu-propriétaire, sans âge renseigné pour "
        "l'usufruitier"
    ),
    "aucune_donation": "aucune donation antérieure n'est déclarée pour {defunt}",
    "aucun_contrat_assurance_vie": "aucun contrat d'assurance-vie n'est déclaré pour {defunt}",
    "souche_sans_descendance": (
        "{auteur} est déclaré décédé sans aucun enfant renseigné : cette souche ne recueille donc "
        "aucune part par représentation"
    ),
}

_GABARIT_RELANCE = (
    "Tu rédiges une relance polie et brève, en français, à destination d'un utilisateur qui "
    "simule une succession. Formule une seule question à partir du constat suivant, sans jamais "
    "ajouter de chiffre ni de fait qui n'y figure pas : {fait_a_confirmer}. "
    "Fondement : {fondement_article}."
)


def formuler_relance(constat: Constat, llm: LLMRouter) -> str:
    """Seul point de contact avec le LLM de ce module : il ne choisit jamais *si* une relance est
    nécessaire (`detecter` ci-dessus l'a déjà décidé), seulement comment la mettre en mots."""
    from devolu.adapters.llm.guards import valider_valeurs

    valider_valeurs([constat.fondement_article, *constat.contexte.values()])
    fait = _GABARITS_FAIT[constat.code].format(**constat.contexte)
    prompt = _GABARIT_RELANCE.format(
        fait_a_confirmer=fait, fondement_article=constat.fondement_article
    )
    return llm.completion(alias="fast", prompt=prompt)


def adversary(state: SimulationState, llm: LLMRouter) -> SimulationState:
    """Le nœud de graphe : ne pose que les constats *de silence* (`bloquant=False`) — les
    constats bloquants sont déjà traités par `agents/nodes/elicitor.py`, qui appelle `detecter`
    lui-même (voir sa docstring). Chaque constat de silence n'est posé qu'une fois par
    conversation (`alertes_posees`), et au plus `MAX_ITERATIONS` questions au total."""
    case = family_graph_de(state)
    defunt = state["defunt"]
    deja_posees = state.get("alertes_posees", ())
    iterations = state.get("iterations_adversary", 0)

    a_poser = [c for c in detecter(case, defunt) if not c.bloquant and c.code not in deja_posees]
    if not a_poser or iterations >= MAX_ITERATIONS:
        return {**state}

    constat = a_poser[0]
    question = Question(
        code=constat.code,
        texte=formuler_relance(constat, llm),
        fondement_article=constat.fondement_article,
        origine="adversary",
    )
    reponse = str(interrupt(dataclasses.asdict(question)))
    return {
        **state,
        "iterations_adversary": iterations + 1,
        "alertes_posees": (*deja_posees, constat.code),
        "historique_elicitation": (
            *state.get("historique_elicitation", ()),
            EchangeElicitation(question=question, reponse=reponse),
        ),
    }


def a_encore_des_constats_bloquants(state: SimulationState) -> bool:
    """Utilisé par `agents/graph.py` pour décider si `adversary → elicitor` doit reboucler : un
    constat bloquant subsiste (bien commun sans régime, démembrement sans âge) tant que la
    réponse précédente n'a pas pu être classée en valeur légale (voir `elicitor._classer_age`)."""
    return any(c.bloquant for c in detecter(family_graph_de(state), state["defunt"]))
