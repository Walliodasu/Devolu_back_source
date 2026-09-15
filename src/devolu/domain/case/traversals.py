"""Traversées du graphe familial — Python pur, jamais Neo4j (décision D1, ADR-001).

C'est le cœur de la simplification structurante du projet : la représentation à profondeur
inconnue (CDC §2.4) se résout ici par un parcours récursif borné, pas par une requête Cypher sur
un graphe projeté. Un arbre familial de 5 à 30 nœuds se parcourt en quelques microsecondes en
mémoire ; la promesse « le serveur ne stocke rien » en sort renforcée, pas affaiblie.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from devolu.domain.case.models import FamilyGraph
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.values import Ref

Ordre = Literal[
    "descendants",
    "peres_meres_et_collateraux_privilegies",
    "ascendants_ordinaires",
    "collateraux_ordinaires",
]


@dataclass(frozen=True, slots=True)
class Souche:
    """Une souche du premier ordre : l'enfant direct du défunt qui l'origine, vivant ou
    prédécédé (C. civ. art. 734, 751-753)."""

    auteur: Ref


@dataclass(frozen=True, slots=True)
class Representant:
    """Une personne qui recueille effectivement une part — soit directement (elle est elle-même
    l'auteur de la souche et elle est vivante), soit par représentation (art. 751 C. civ.)."""

    ref: Ref
    souche: Ref  # l'auteur de la souche représentée (voir `Souche.auteur`)
    degre: int  # degré de parenté avec le défunt : 1 = enfant, 2 = petit-enfant, etc.
    # Part de la souche qui revient à ce représentant, par subdivision récursive (C. civ. art. 753 :
    # « s'il y a lieu, par subdivision de souche ») — les `part_relative` de tous les représentants
    # d'une même souche somment exactement à 1. **Jamais** un simple `1 / nombre_de_representants` :
    # une souche à bifurcation interne (un prédécédé dont certains enfants sont eux-mêmes
    # prédécédés et d'autres vivants) donnerait un résultat faux avec un partage à plat entre
    # toutes les feuilles — trouvé par la vérification indépendante de la phase P4 (ROUGE).
    part_relative: Fraction


def _verifier_existe(g: FamilyGraph, ref: Ref) -> None:
    """Lève `KeyError` si `ref` n'existe pas dans le graphe — plutôt que de laisser une référence
    inconnue (typiquement une faute de frappe côté appelant) traverser silencieusement une
    traversée et produire un résultat vide indiscernable d'un cas légitime (ex. une souche
    réellement sans aucun représentant). Trouvé par la vérification indépendante de la phase P2 :
    sans ce garde-fou, `ordre_appele` sur un `defunt` inexistant levait `ConfigurationNonGeree`
    avec un message qui laissait croire qu'on avait bien vérifié l'absence de descendant."""
    if ref not in g.personnes:
        raise KeyError(f"{ref!r} n'existe pas dans le graphe familial")


def souches(g: FamilyGraph, defunt: Ref) -> list[Souche]:
    """Les souches du premier ordre : un enfant direct du défunt par souche, vivant ou non.

    Triées par référence pour que le résultat soit déterministe (NFR Déterminisme, CDC §1.8) —
    l'ordre des enfants dans `liens_enfant` ne doit jamais influer sur la sortie.
    """
    _verifier_existe(g, defunt)
    return [Souche(auteur=ref) for ref in sorted(g.enfants_de.get(defunt, ()))]


def representants(g: FamilyGraph, souche_auteur: Ref, max_degre: int = 6) -> list[Representant]:
    """Les personnes qui recueillent effectivement la part de la souche `souche_auteur`, chacune
    avec sa `part_relative` exacte (fraction de la part de la souche, décision D4).

    Règle exacte (C. civ. art. 751, 753) : si l'auteur de la souche est vivant, il recueille seul,
    la totalité de la part de la souche. S'il est prédécédé, on descend dans ses propres
    descendants ; **on ne représente que si tous les échelons intermédiaires sont éteints** —
    l'équivalent Python du `ALL(n IN nodes(chemin) WHERE n.vivant = false)` du CDC §2.4 : dès qu'un
    vivant est trouvé sur une branche, on s'arrête là (il hérite directement, sans subdivision
    supplémentaire sous lui) et on ne descend pas plus bas sur cette branche.

    La subdivision est **récursive**, pas un simple partage à plat entre toutes les personnes
    finalement vivantes : à chaque échelon prédécédé qui a plusieurs enfants, la part reçue à cet
    échelon se divise également entre eux (art. 753, « par subdivision de souche »), et seule la
    part qui atteint effectivement un vivant lui est attribuée. Une souche à bifurcation interne —
    un prédécédé dont un enfant est vivant et un autre lui-même prédécédé avec descendance — donne
    donc des parts différentes selon la profondeur de chaque branche, jamais une part égale entre
    tous les représentants finaux.
    """
    _verifier_existe(g, souche_auteur)
    resultats: list[Representant] = []
    # Une branche interne s'est-elle éteinte sans descendance ? On ne peut pas décider "lever ou
    # pas" localement, au moment où on la rencontre : une lignée à enfant unique qui s'éteint au
    # 3ᵉ degré, sans aucune bifurcation, doit donner une souche vide (cas légitime) exactement
    # comme si elle s'était éteinte au 1ᵉʳ degré — alors qu'une extinction au même degré, mais à
    # côté d'un frère vivant, doit lever une erreur (accroissement intra-souche hors périmètre).
    # Seul un premier passage complet permet de savoir laquelle des deux situations on a : trouvé
    # par la re-vérification indépendante de la phase P4, après une première correction (ROUGE)
    # qui décidait localement sur le seul critère `degre == 1` — et qui faisait donc planter une
    # lignée ordinaire s'éteignant sans bifurcation au-delà du premier degré.
    branche_eteinte_sans_descendance = False

    def _descendre(ref: Ref, degre: int, part: Fraction) -> None:
        nonlocal branche_eteinte_sans_descendance
        if degre > max_degre:
            raise ConfigurationNonGeree(
                f"représentation au-delà de {max_degre} degrés depuis la souche "
                f"{souche_auteur!r} (atteint via {ref!r}) : configuration non gérée, "
                "signalée plutôt qu'approximée (NFR aveu d'ignorance)"
            )
        if g.vivant(ref):
            resultats.append(
                Representant(ref=ref, souche=souche_auteur, degre=degre, part_relative=part)
            )
            return
        enfants = sorted(g.enfants_de.get(ref, ()))
        if not enfants:
            branche_eteinte_sans_descendance = True
            return
        part_par_enfant = part / len(enfants)
        for enfant in enfants:
            _descendre(enfant, degre + 1, part_par_enfant)

    _descendre(souche_auteur, 1, Fraction(1))

    if not resultats:
        # La souche entière est éteinte, à quelque degré que ce soit, sans aucun représentant nulle
        # part : cas légitime, déjà traité par l'appelant (`_souches_peuplees` exclut une souche
        # sans représentant, ce qui redistribue correctement sa part aux autres souches — droit
        # d'accroissement entre souches du premier ordre). Liste vide, jamais une erreur.
        return resultats
    if branche_eteinte_sans_descendance:
        # Au moins un représentant existe ailleurs dans la souche, mais une autre branche interne
        # s'est éteinte sans descendance : le droit d'accroissement *entre co-représentants d'une
        # même souche* redistribuerait sa part aux branches survivantes, mais ce mécanisme n'est
        # pas dans le périmètre du POC — signalé plutôt qu'une part silencieusement perdue, qui
        # romprait l'invariant « somme des parts de la souche = 1 ».
        raise ConfigurationNonGeree(
            f"une branche interne à la souche {souche_auteur!r} est éteinte sans aucune "
            "descendance alors que la souche a des représentants par ailleurs : le droit "
            "d'accroissement entre co-représentants d'une même souche est hors du périmètre du "
            "POC (voir .claude/TODO.md, §0 ter)"
        )
    return resultats


def degre_parente(g: FamilyGraph, a: Ref, b: Ref) -> int | None:
    """Degré de parenté civil entre `a` et `b` : le nombre de générations jusqu'à l'ancêtre commun
    le plus proche, additionnées des deux côtés — ce qui revient à la longueur du plus court
    chemin dans le graphe non orienté parent-enfant. `None` si aucune filiation ne les relie.

    Cette définition unique couvre uniformément la ligne directe (parent-enfant : degré 1 ;
    grand-parent-petit-enfant : degré 2) et la ligne collatérale (frères et sœurs, qui partagent
    un parent commun : degré 2), sans code séparé pour chaque cas.
    """
    _verifier_existe(g, a)
    _verifier_existe(g, b)
    if a == b:
        return 0

    visites = {a}
    file: deque[tuple[Ref, int]] = deque([(a, 0)])
    while file:
        courant, distance = file.popleft()
        voisins = set(g.enfants_de.get(courant, ())) | set(g.parents_de.get(courant, ()))
        for voisin in voisins:
            if voisin == b:
                return distance + 1
            if voisin not in visites:
                visites.add(voisin)
                file.append((voisin, distance + 1))
    return None


def ordre_appele(g: FamilyGraph, defunt: Ref) -> Ordre:
    """Détermine l'ordre d'héritiers appelé (C. civ. art. 734).

    Seul l'ordre des descendants est résolu par ce module : c'est le seul ordre dans le périmètre
    du POC (voir `.claude/TODO.md`, §0 ter). Si le défunt n'a aucun descendant vivant ou
    représenté, ce n'est pas une absence de résultat mais une configuration hors périmètre — elle
    est signalée comme telle plutôt qu'approximée en tentant de deviner les ordres 2 à 4 (père et
    mère, collatéraux privilégiés, ascendants et collatéraux ordinaires).
    """
    for souche in souches(g, defunt):
        if representants(g, souche.auteur):
            return "descendants"
    raise ConfigurationNonGeree(
        f"{defunt!r} n'a aucun descendant vivant ou représenté : la détermination des ordres "
        "2 à 4 (père/mère et collatéraux privilégiés, ascendants ordinaires, collatéraux "
        "ordinaires) est hors du périmètre du POC"
    )
