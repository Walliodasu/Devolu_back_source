"""L'agent adverse — détection déterministe (décision D8, ADR-008).

Écart assumé vs CDC §2.6, qui marque cet agent « LLM : Oui » pour la détection elle-même : ici, la
liste des constats est fixée en Python, jamais laissée au jugement d'un modèle. Le LLM
(`formuler_relance` ci-dessous, seule fonction qui l'appelle) n'intervient que pour formuler la
relance en français à partir d'un `Constat` déjà posé.

Deux catégories de constat, jamais confondues :
- **bloquants** (`bloquant=True`) : la donnée manquante empêcherait un résolveur d'aboutir *et*
  peut être repliée dans `case` par une réponse en langage libre à une seule valeur substituable
  (aujourd'hui, seul l'âge de l'usufruitier — un démembrement sans âge — remplit les deux
  conditions à la fois : R2 lève `FaitManquant` pour ce fait, détecté ici *avant* d'appeler les
  résolveurs pour ne jamais les laisser planter en aval, et `agents/nodes/elicitor.py` sait
  reboucler dessus, boucle `adversary → elicitor`) ;
- **de silence** (`bloquant=False`) : soit rien n'empêche le calcul (aucune donation, aucun
  contrat d'assurance-vie, une souche dont l'auteur est décédé sans aucune descendance renseignée),
  soit R2 lèverait bien `FaitManquant` mais la réponse ne peut pas être repliée dans `case` en une
  seule valeur substituable (un bien commun sans régime matrimonial : y répondre supposerait de
  faire apparaître un lien conjugal entier, pas une valeur — voir `agents/nodes/elicitor.py`).
  Dans les deux cas, posés une seule fois, actés dans le rapport final
  (`agents/nodes/redactor.py`), sans tentative de transformer une réponse en langage libre en
  `Donation`/`Contrat`/lien conjugal structuré — ce serait de l'extraction d'entités non bornée,
  hors du périmètre P6 (voir `.claude/TODO.md`, §0 ter). **Ne jamais marquer `bloquant=True` un
  constat que l'élicitor ne sait pas reboucler** : `agents/graph.py::_route_apres_adversary`
  reboucle vers `elicitor` tant qu'un constat bloquant subsiste, sans egard à qui sait le
  traiter — un constat bloquant que personne ne traite jamais fait tourner le graphe indéfiniment
  (`iterations_elicitor` ne progresse que si l'élicitor pose réellement une question), jusqu'à ce
  que LangGraph lève `GraphRecursionError` en plein flux SSE déjà démarré. C'est exactement le bug
  trouvé et corrigé lors de la vérification indépendante de P6 : `regime_matrimonial` était classé
  `bloquant=True` alors qu'aucun nœud ne le traite jamais — corrigé en `bloquant=False` ci-dessous.

`Constat.contexte` ne porte que des fragments dynamiques (`Ref`, code d'article) — jamais une
phrase déjà composée : c'est `formuler_relance` qui les assemble, après les avoir fait passer par
`adapters.llm.guards.valider_valeurs` un par un, jamais le résultat déjà assemblé (voir la
docstring de ce module).
"""

from __future__ import annotations

import dataclasses
import re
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
                    # `bloquant=False` : R2 lève bien `FaitManquant` pour ce fait (voir
                    # `domain.resolvers.r2_liquidation`), mais aucun nœud ne sait le reboucler
                    # (voir la docstring du module ci-dessus, et `agents/nodes/elicitor.py`) — le
                    # marquer bloquant ferait tourner `adversary → elicitor` indéfiniment, car
                    # `_route_apres_adversary` (agents/graph.py) reboucle tant qu'un constat
                    # bloquant subsiste, sans jamais progresser (`iterations_elicitor` ne
                    # s'incrémente que si l'élicitor pose réellement une question). Posé une fois
                    # comme un constat de silence, puis acté comme avertissement.
                    bloquant=False,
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
    # « consentie par » / « souscrit par » et non « pour » : avec « pour {defunt} », le LLM a lu le
    # défunt comme *bénéficiaire* de la donation (« aucune donation consentie à Paul ? »).
    "aucune_donation": (
        "{defunt}, la personne décédée, n'a déclaré aucune donation consentie par elle de son "
        "vivant"
    ),
    "aucun_contrat_assurance_vie": (
        "aucun contrat d'assurance-vie souscrit par {defunt}, la personne décédée, n'est déclaré"
    ),
    "souche_sans_descendance": (
        "{auteur} est déclaré décédé sans aucun enfant renseigné : cette souche ne recueille donc "
        "aucune part par représentation"
    ),
}

# Ce que chaque question demande, décidé ici comme le constat lui-même. Avec le seul constat, Amazon
# Nova demandait si l'article 669 « s'applique » au lieu de demander l'âge de l'usufruitier.
_DEMANDES: dict[str, str] = {
    "regime_matrimonial": "si {defunt} était marié, et sous quel régime matrimonial",
    "age_usufruitier": "l'âge de l'usufruitier du bien {bien}",
    "aucune_donation": "si {defunt} avait consenti des donations de son vivant",
    "aucun_contrat_assurance_vie": "si {defunt} avait souscrit un contrat d'assurance-vie",
    "souche_sans_descendance": "si {auteur} avait des enfants",
}

# Commune à toutes les questions : le front affiche le texte tel quel. Sans elle, Amazon Nova écrit
# une lettre (titre « ### », « Bonjour Paul » adressé au défunt, « [Votre nom] » en signature) :
# constaté sur le site en ligne.
CONSIGNE_QUESTION = (
    " Réponds uniquement par la question, en une ou deux phrases de texte brut : aucun titre, "
    "aucune mise en forme Markdown, aucune salutation ni signature. Les noms du constat désignent "
    "des personnes ou des biens du dossier, jamais la personne à qui tu t'adresses."
)

_GABARIT_RELANCE = (
    "Tu rédiges une relance polie et brève, en français, à destination d'un utilisateur qui "
    "simule une succession. Demande-lui {demande}. Contexte, à ne pas compléter d'un chiffre ni "
    "d'un fait qui n'y figure pas : {fait_a_confirmer}. "
    "Fondement : {fondement_article}." + CONSIGNE_QUESTION
)


def texte_brut(texte: str) -> str:
    """Retire le Markdown qu'un modèle ajoute parfois malgré la consigne (« **bien1** »)."""
    return re.sub(r"\*\*|__|`|^#+\s*", "", texte, flags=re.MULTILINE).strip()


def formuler_relance(constat: Constat, llm: LLMRouter) -> str:
    """Seul point de contact avec le LLM de ce module : il ne choisit jamais *si* une relance est
    nécessaire (`detecter` ci-dessus l'a déjà décidé), seulement comment la mettre en mots."""
    from devolu.adapters.llm.guards import valider_valeurs

    valider_valeurs([constat.fondement_article, *constat.contexte.values()])
    fait = _GABARITS_FAIT[constat.code].format(**constat.contexte)
    prompt = _GABARIT_RELANCE.format(
        demande=_DEMANDES[constat.code].format(**constat.contexte),
        fait_a_confirmer=fait,
        fondement_article=constat.fondement_article,
    )
    return texte_brut(llm.completion(alias="fast", prompt=prompt))


def _acter_sans_question(state: SimulationState, constats: list[Constat]) -> SimulationState:
    """Bascule les constats de silence restants directement en avertissement, sans LLM ni
    `interrupt()` — utilisé quand le budget de questions interactives (`MAX_ITERATIONS`) est
    épuisé. Trouvé en vérification indépendante (P6) : au-delà de `MAX_ITERATIONS` constats de
    silence simultanés, `adversary` s'arrêtait de poser des questions et ne faisait plus rien du
    tout pour les suivants — ni question, ni avertissement, ni mention dans le rapport final. Une
    configuration non couverte doit être signalée, jamais tue (CLAUDE.md), donc jamais simplement
    abandonnée faute de budget : le fait déjà connu (`_GABARITS_FAIT`, le même texte que la
    relance aurait porté) est ajouté tel quel, sans reformulation LLM, puisqu'aucune réponse
    utilisateur n'est de toute façon attendue ici."""
    deja_posees = state.get("alertes_posees", ())
    avertissements = state.get("avertissements", ())
    for constat in constats:
        fait = _GABARITS_FAIT[constat.code].format(**constat.contexte)
        if fait not in avertissements:
            avertissements = (*avertissements, fait)
    return {
        **state,
        "alertes_posees": (*deja_posees, *(c.code for c in constats)),
        "avertissements": avertissements,
    }


def adversary(state: SimulationState, llm: LLMRouter) -> SimulationState:
    """Le nœud de graphe : ne pose que les constats *de silence* (`bloquant=False`) — les
    constats bloquants sont déjà traités par `agents/nodes/elicitor.py`, qui appelle `detecter`
    lui-même (voir sa docstring). Chaque constat de silence n'est posé qu'une fois par
    conversation (`alertes_posees`), et au plus `MAX_ITERATIONS` questions interactives au total —
    au-delà, les constats de silence restants sont tout de même actés comme avertissement (voir
    `_acter_sans_question`), jamais simplement abandonnés."""
    case = family_graph_de(state)
    defunt = state["defunt"]
    deja_posees = state.get("alertes_posees", ())
    iterations = state.get("iterations_adversary", 0)

    a_poser = [c for c in detecter(case, defunt) if not c.bloquant and c.code not in deja_posees]
    if not a_poser:
        return {**state}
    if iterations >= MAX_ITERATIONS:
        return _acter_sans_question(state, a_poser)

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
    constat bloquant subsiste (aujourd'hui, seul un démembrement sans âge d'usufruitier peut
    l'être — voir la docstring du module ci-dessus) tant que la réponse précédente n'a pas pu être
    classée en valeur légale (voir `elicitor._classer_age`)."""
    return any(c.bloquant for c in detecter(family_graph_de(state), state["defunt"]))
