"""R1 — le résolveur de dévolution. Aucun LLM ici : ordres, degrés, représentation, réserve et
droits du conjoint survivant sont du Python déterministe, testé sans base ni réseau.

Périmètre du POC (voir `.claude/TODO.md`, §0 ter) : seul l'ordre des descendants (C. civ. art. 734,
1°) est résolu. Un défunt sans descendant vivant ou représenté déclenche `ConfigurationNonGeree`
plutôt qu'une tentative de deviner les ordres 2 à 4 (père et mère, collatéraux privilégiés,
ascendants et collatéraux ordinaires) — NFR « aveu d'ignorance ». La fente (art. 746-749, propre
aux 3ᵉ et 4ᵉ ordres) est donc également hors périmètre.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import Literal

from devolu.domain.case.models import FamilyGraph
from devolu.domain.case.traversals import Representant, Souche, representants, souches
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.values import Ref
from devolu.ports.referentiel import ReferentielReader

OptionConjoint = Literal["quart_pp", "usufruit_total", "non_exercee", "sans_objet"]
Demembrement = Literal["aucun", "usufruit_total", "nue_propriete"]


@dataclass(frozen=True, slots=True)
class HeritierDevolution:
    """Un héritier et sa part, avec son fondement légal.

    `quote_part` s'interprète selon `demembrement` : la part de pleine propriété si `"aucun"`, la
    part de nue-propriété si `"nue_propriete"` (les deux partitionnent ensemble le capital
    successoral, et somment donc à 1 avec les héritiers en pleine propriété — décision D4) ; sur
    le conjoint recueillant l'usufruit de la totalité (`"usufruit_total"`), `quote_part` vaut
    toujours `Fraction(1)`, un droit sur l'ensemble de la masse plutôt qu'une part du capital.
    """

    ref: Ref
    lien_parente: str  # "enfant" ou "conjoint" — code du référentiel (liens_parente.yaml)
    degre: int
    quote_part: Fraction
    fondement_article: str
    demembrement: Demembrement = "aucun"
    souche: Ref | None = None  # rempli si héritier par représentation (voir `Representant.souche`)
    represente: bool = False


@dataclass(frozen=True, slots=True)
class DevolutionVariante:
    """Une branche de dévolution complète. Normalement unique ; **deux** instances si l'option du
    conjoint (décision D7, art. 757 C. civ.) n'est pas exercée alors que la loi lui en ouvre une —
    le produit compare les deux plutôt que d'en deviner une (NFR aveu d'ignorance)."""

    libelle: OptionConjoint
    heritiers: tuple[HeritierDevolution, ...]
    reserve: Fraction
    quotite_disponible: Fraction


@dataclass(frozen=True, slots=True)
class Devolution:
    defunt: Ref
    variantes: tuple[DevolutionVariante, ...]
    configurations_non_gerees: tuple[str, ...] = ()


_ARTICLE_ORDRES = "C. civ. art. 734"
_ARTICLE_REPRESENTATION = "C. civ. art. 751, 753"
_ARTICLE_CONJOINT = "C. civ. art. 757"


def _souches_peuplees(case: FamilyGraph, defunt: Ref) -> list[tuple[Souche, list[Representant]]]:
    """Les souches du premier ordre qui ont au moins un représentant, chacune avec la liste de ses
    représentants — pour ne parcourir `representants()` qu'une seule fois par souche."""
    resultat: list[tuple[Souche, list[Representant]]] = []
    for souche in souches(case, defunt):
        reps = representants(case, souche.auteur)
        if reps:
            resultat.append((souche, reps))
    return resultat


def _tous_enfants_communs(
    case: FamilyGraph, conjoint_ref: Ref, souches_peuplees: list[tuple[Souche, list[Representant]]]
) -> bool:
    """Vrai si chaque souche du premier ordre a `conjoint_ref` comme second parent — c'est la
    condition de l'art. 757 pour que le conjoint dispose de l'option (quart en pleine propriété OU
    usufruit total) ; si un seul enfant n'est pas issu des deux, l'option disparaît et le conjoint
    n'a droit qu'au quart en pleine propriété (sans choix)."""
    for souche, _reps in souches_peuplees:
        if conjoint_ref not in case.parents_de.get(souche.auteur, ()):
            return False
    return True


def _heritiers_descendants(
    souches_peuplees: list[tuple[Souche, list[Representant]]],
    part_descendants: Fraction,
    demembrement: Demembrement,
) -> list[HeritierDevolution]:
    """Répartit `part_descendants` (la fraction de la succession qui revient aux descendants,
    `Fraction(1)` en l'absence de conjoint, ou `3/4` s'il y a un conjoint en quart_pp) également
    entre les souches, puis, au sein de chaque souche, selon la `part_relative` — exacte, calculée
    par subdivision récursive (C. civ. art. 753) — de chaque représentant.

    **Jamais** un partage à parts égales entre tous les représentants finaux d'une souche : une
    souche à bifurcation interne (un prédécédé dont un enfant est vivant et un autre lui-même
    prédécédé avec descendance) donne des parts différentes selon la profondeur de chaque branche
    — voir `Representant.part_relative` et `case.traversals.representants`.
    """
    heritiers: list[HeritierDevolution] = []
    part_par_souche = part_descendants / len(souches_peuplees)
    for souche, reps in souches_peuplees:
        for representant in reps:
            par_representation = representant.degre > 1
            heritiers.append(
                HeritierDevolution(
                    ref=representant.ref,
                    lien_parente="enfant",
                    degre=representant.degre,
                    quote_part=part_par_souche * representant.part_relative,
                    fondement_article=(
                        _ARTICLE_REPRESENTATION if par_representation else _ARTICLE_ORDRES
                    ),
                    demembrement=demembrement,
                    souche=souche.auteur if par_representation else None,
                    represente=par_representation,
                )
            )
    return heritiers


def resoudre_devolution(
    case: FamilyGraph,
    defunt: Ref,
    as_of: date,
    option_conjoint: OptionConjoint,
    ref: ReferentielReader,
) -> Devolution:
    """Résout la dévolution successorale de `defunt`. Ordre des descendants uniquement (périmètre
    POC) ; toute autre configuration est signalée via `configurations_non_gerees`, jamais devinée.
    """
    configurations_non_gerees: list[str] = []

    souches_peuplees = _souches_peuplees(case, defunt)
    if not souches_peuplees:
        raise ConfigurationNonGeree(
            f"{defunt!r} n'a aucun descendant vivant ou représenté : la détermination des "
            "ordres 2 à 4 (père/mère et collatéraux privilégiés, ascendants ordinaires, "
            "collatéraux ordinaires) est hors du périmètre du POC (voir .claude/TODO.md, §0 ter)"
        )

    nb_souches = len(souches_peuplees)
    reserve = ref.reserve(nb_souches, as_of)
    quotite_disponible = Fraction(1) - reserve

    # Le partenaire de PACS n'est jamais héritier ab intestat (voir LienPacs) — vérifié
    # explicitement plutôt que simplement absent du code, pour que le piège reste testable.
    partenaire_pacs = case.partenaire_pacs_de(defunt)
    if partenaire_pacs is not None and case.vivant(partenaire_pacs):
        configurations_non_gerees.append(
            f"{partenaire_pacs!r} est partenaire de PACS de {defunt!r} : exonéré fiscalement "
            "(CGI art. 796-0 bis) mais non héritier ab intestat — aucune part ne lui est "
            "attribuée par ce résolveur, conformément à la loi"
        )

    conjoint_ref: Ref | None = None
    lien_conjoint = case.conjoint_de(defunt)
    if lien_conjoint is not None:
        candidat = (
            lien_conjoint.epoux_b if lien_conjoint.epoux_a == defunt else lien_conjoint.epoux_a
        )
        if case.vivant(candidat):
            conjoint_ref = candidat  # le conjoint prédécédé n'a aucun droit propre

    if conjoint_ref is None:
        heritiers = _heritiers_descendants(souches_peuplees, Fraction(1), "aucun")
        variante = DevolutionVariante(
            libelle="sans_objet",
            heritiers=tuple(heritiers),
            reserve=reserve,
            quotite_disponible=quotite_disponible,
        )
        return Devolution(
            defunt=defunt,
            variantes=(variante,),
            configurations_non_gerees=tuple(configurations_non_gerees),
        )

    def _variante_quart_pp(conjoint_ref: Ref = conjoint_ref) -> DevolutionVariante:
        conjoint = HeritierDevolution(
            ref=conjoint_ref,
            lien_parente="conjoint",
            degre=0,
            quote_part=Fraction(1, 4),
            fondement_article=_ARTICLE_CONJOINT,
        )
        descendants = _heritiers_descendants(souches_peuplees, Fraction(3, 4), "aucun")
        return DevolutionVariante(
            libelle="quart_pp",
            heritiers=(conjoint, *descendants),
            reserve=reserve,
            quotite_disponible=quotite_disponible,
        )

    def _variante_usufruit_total(conjoint_ref: Ref = conjoint_ref) -> DevolutionVariante:
        conjoint = HeritierDevolution(
            ref=conjoint_ref,
            lien_parente="conjoint",
            degre=0,
            quote_part=Fraction(1),
            fondement_article=_ARTICLE_CONJOINT,
            demembrement="usufruit_total",
        )
        descendants = _heritiers_descendants(souches_peuplees, Fraction(1), "nue_propriete")
        return DevolutionVariante(
            libelle="usufruit_total",
            heritiers=(conjoint, *descendants),
            reserve=reserve,
            quotite_disponible=quotite_disponible,
        )

    tous_communs = _tous_enfants_communs(case, conjoint_ref, souches_peuplees)

    if not tous_communs:
        # Un ou plusieurs enfants ne sont pas issus des deux époux : l'option disparaît, le
        # conjoint n'a droit qu'au quart en pleine propriété (art. 757, alinéa 2), sans choix.
        return Devolution(
            defunt=defunt,
            variantes=(_variante_quart_pp(),),
            configurations_non_gerees=tuple(configurations_non_gerees),
        )

    if option_conjoint == "usufruit_total":
        return Devolution(
            defunt=defunt,
            variantes=(_variante_usufruit_total(),),
            configurations_non_gerees=tuple(configurations_non_gerees),
        )
    if option_conjoint in ("quart_pp", "sans_objet"):
        return Devolution(
            defunt=defunt,
            variantes=(_variante_quart_pp(),),
            configurations_non_gerees=tuple(configurations_non_gerees),
        )

    # option_conjoint == "non_exercee" : l'option existe (tous enfants communs) mais le cas ne dit
    # pas laquelle le conjoint choisit — décision D7, les deux branches sont retournées plutôt que
    # d'en deviner une.
    return Devolution(
        defunt=defunt,
        variantes=(_variante_quart_pp(), _variante_usufruit_total()),
        configurations_non_gerees=tuple(configurations_non_gerees),
    )
