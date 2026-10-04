"""R2 — le résolveur de liquidation. Aucun LLM ici. Produit deux masses distinctes (décision D6,
ADR-006) : la masse civile (C. civ. art. 922, sert la réserve) et la masse partageable qui se
répartit effectivement selon les quotes-parts de R1 — deux périmètres et deux règles de
valorisation différents, jamais confondus.

Périmètre du POC (voir `.claude/TODO.md`, §0 ter) : pas de passif dans `EntreeCas` (aucun des 9 cas
n'en a) — l'actif net vaut donc l'actif brut, la soustraction reste explicite dans le code et dans
les lignes de calcul pour ne pas la perdre le jour où un cas en a besoin.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction

from devolu.domain.case.models import Bien, Donation, FamilyGraph
from devolu.domain.errors import ConfigurationNonGeree, FaitManquant
from devolu.domain.libelles import euros
from devolu.domain.resolvers.r1_devolution import DevolutionVariante
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref, age_revolu
from devolu.ports.referentiel import ReferentielReader

_ARTICLE_COMMUNAUTE = "C. civ. art. 1401"
_ARTICLE_SEPARATION = "C. civ. art. 1536"
_ARTICLE_USUFRUIT = "CGI art. 669"
_ARTICLE_MASSE_RESERVE = "C. civ. art. 922"


@dataclass(frozen=True, slots=True)
class MasseCivile:
    """Art. 922 C. civ. — sert exclusivement la réserve et la quotité disponible (D6). Réunit
    fictivement *toutes* les donations du défunt, sans la limite de quinze ans du rappel fiscal
    (ADR-013) : une donation de vingt ans ne pèse plus sur le calcul fiscal (R3) mais pèse toujours
    ici."""

    actif_net: Decimal
    donations_reunies: Decimal
    total: Decimal
    lignes: tuple[LigneCalcul, ...]


@dataclass(frozen=True, slots=True)
class Liquidation:
    masse_civile: MasseCivile
    # Ce qui se répartit effectivement selon les quotes-parts de R1 — l'actif net du défunt,
    # après liquidation du régime matrimonial et valorisation des démembrements ; n'inclut PAS les
    # donations réunies fictivement (déjà chez le donataire, pas dans la succession à partager).
    masse_partageable: Decimal
    parts_brutes: dict[Ref, Decimal]  # par héritier civil (R1), en euros
    lignes: tuple[LigneCalcul, ...]


def _valeur_bien_dans_succession(
    bien: Bien, defunt: Ref, as_of: date, ref: ReferentielReader
) -> tuple[Decimal, list[LigneCalcul]]:
    """La valeur d'un bien qui entre effectivement dans la succession de `defunt` : la totalité
    pour un bien propre en pleine propriété, la quotité de nue-propriété pour un bien démembré où
    le défunt était nu-propriétaire, zéro pour un bien où il était usufruitier (l'usufruit
    s'éteint à son décès, sans droits — le nu-propriétaire recueille la pleine propriété
    automatiquement, CDC "Sur quoi on calcule")."""
    lignes: list[LigneCalcul] = []

    if bien.demembrement is None or bien.demembrement.role_defunt == "pleine_propriete":
        return bien.valeur_pleine_propriete, lignes

    if bien.demembrement.role_defunt == "usufruitier":
        lignes.append(
            LigneCalcul(
                libelle=f"Bien {bien.ref} : usufruit du défunt, éteint au décès",
                montant=Decimal("0"),
                operation="constat",
                article="C. civ. art. 617",
                article_version=as_of,
                detail="L'usufruit s'éteint par la mort de l'usufruitier ; le nu-propriétaire "
                "recueille la pleine propriété sans droits supplémentaires.",
            )
        )
        return Decimal("0"), lignes

    # role_defunt == "nu_proprietaire"
    age = bien.demembrement.age_usufruitier
    if age is None:
        # Jamais deviné : l'art. 669 barème l'usufruit par tranche d'âge révolu (ADR-014), donc
        # aucun calcul n'est possible sans lui. Signalé comme `FaitManquant` (D8, ADR-008), pas
        # comme une erreur générique : c'est exactement le fait que l'agent adverse (phase P6,
        # `agents/nodes/adversary.py`) détecte et relance sans jamais l'approximer.
        raise FaitManquant(
            code="age_usufruitier",
            fondement_article=_ARTICLE_USUFRUIT,
            message=(
                f"bien {bien.ref!r} démembré (défunt nu-propriétaire) sans âge de l'usufruitier : "
                "le barème de l'art. 669 ne peut être appliqué sans cet âge"
            ),
            ref=bien.demembrement.tiers_ref,
        )
    quotite_usufruit = ref.quotite_usufruit(age, as_of)
    quotite_nue_propriete = Fraction(1) - quotite_usufruit
    valeur_np = (
        bien.valeur_pleine_propriete
        * Decimal(quotite_nue_propriete.numerator)
        / Decimal(quotite_nue_propriete.denominator)
    )
    lignes.append(
        LigneCalcul(
            libelle=f"Bien {bien.ref} : quotité de nue-propriété (usufruitier {age} ans révolus)",
            montant=valeur_np,
            operation="demembrement",
            article=_ARTICLE_USUFRUIT,
            article_version=as_of,
            detail=(
                f"{euros(bien.valeur_pleine_propriete)} € x {quotite_nue_propriete} "
                f"(nue-propriété, art. 669)"
            ),
        )
    )
    return valeur_np, lignes


def liquider(
    graphe: FamilyGraph,
    defunt: Ref,
    variante: DevolutionVariante,
    as_of: date,
    ref: ReferentielReader,
) -> Liquidation:
    """Liquide le régime matrimonial, valorise les démembrements, produit la masse civile (art.
    922) et répartit la masse partageable selon les quotes-parts de `variante` (produite par R1 —
    R2 ne recalcule jamais une dévolution, il ne fait que valoriser et répartir).

    Seuls les héritiers en pleine propriété ou en nue-propriété reçoivent une `part_brute` en
    euros : un conjoint en `usufruit_total` (décision D7) recueille un droit sur l'ensemble de la
    masse, pas une fraction du capital — cette variante n'est exercée par aucun des 9 cas du POC,
    et sa valorisation précise (usufruit converti en euros selon l'art. 669) attend un cas qui
    l'exerce réellement plutôt que d'être devinée ici.
    """
    lignes: list[LigneCalcul] = []
    actif_brut = Decimal("0")

    lien_conjoint = graphe.conjoint_de(defunt)
    regime = ref.regime(lien_conjoint.regime, as_of) if lien_conjoint is not None else None

    for bien in graphe.biens:
        if bien.proprietaire != defunt:
            continue
        valeur_dans_succession, lignes_bien = _valeur_bien_dans_succession(bien, defunt, as_of, ref)
        lignes.extend(lignes_bien)

        if bien.propre_ou_commun == "commun":
            if regime is None:
                # Même logique que l'âge de l'usufruitier ci-dessus : un fait absent, jamais
                # deviné (D8, ADR-008) — un bien commun suppose un régime matrimonial enregistré,
                # sans quoi aucune liquidation n'est possible.
                raise FaitManquant(
                    code="regime_matrimonial",
                    fondement_article=_ARTICLE_COMMUNAUTE,
                    message=(
                        f"bien {bien.ref!r} déclaré commun mais {defunt!r} n'a pas de régime "
                        "matrimonial enregistré"
                    ),
                    ref=defunt,
                )
            quote_part_defunt = Fraction(1) - regime.quote_part_commune
            part_defunt = (
                valeur_dans_succession
                * Decimal(quote_part_defunt.numerator)
                / Decimal(quote_part_defunt.denominator)
            )
            article_regime = (
                _ARTICLE_COMMUNAUTE if regime.quote_part_commune > 0 else _ARTICLE_SEPARATION
            )
            lignes.append(
                LigneCalcul(
                    libelle=(
                        f"Bien {bien.ref} (commun) : part du défunt après liquidation du régime"
                    ),
                    montant=part_defunt,
                    operation="constat",
                    article=article_regime,
                    article_version=as_of,
                    detail=(
                        f"{euros(valeur_dans_succession)} € x {quote_part_defunt} "
                        f"(le conjoint garde {regime.quote_part_commune} du bien commun)"
                    ),
                )
            )
            actif_brut += part_defunt
        else:
            actif_brut += valeur_dans_succession

    # Aucun passif dans EntreeCas (périmètre POC) : actif net = actif brut. La soustraction reste
    # explicite pour que le jour où un cas porte des dettes, il n'y ait qu'un champ à brancher ici.
    passif = Decimal("0")
    actif_net = actif_brut - passif
    lignes.append(
        LigneCalcul(
            # Pas d'article civil dédié à cette soustraction elle-même (le passif est toujours nul
            # dans le périmètre POC) : rattachée à l'art. 922, la masse dont l'actif net est la
            # composante de départ juste en-dessous.
            libelle="Actif net (actif brut - passif)",
            montant=actif_net,
            operation="constat",
            article=_ARTICLE_MASSE_RESERVE,
            article_version=as_of,
            detail=f"{euros(actif_brut)} € - {euros(passif)} €",
        )
    )

    donations_reunies = _reunion_fictive_donations(graphe.donations, defunt)
    masse_civile_totale = actif_net + donations_reunies
    lignes_masse_civile = [
        LigneCalcul(
            libelle="Réunion fictive des donations antérieures (sans limite de 15 ans)",
            montant=donations_reunies,
            operation="constat",
            article=_ARTICLE_MASSE_RESERVE,
            article_version=as_of,
            detail="Pour le seul calcul de la réserve et de la quotité disponible — distinct du "
            "rappel fiscal (art. 784), qui lui est borné à quinze ans (ADR-013).",
        ),
        LigneCalcul(
            libelle="Masse civile (art. 922)",
            montant=masse_civile_totale,
            operation="constat",
            article=_ARTICLE_MASSE_RESERVE,
            article_version=as_of,
            detail=f"{euros(actif_net)} € (actif net) + {euros(donations_reunies)} € "
            "(donations réunies)",
        ),
    ]
    masse_civile = MasseCivile(
        actif_net=actif_net,
        donations_reunies=donations_reunies,
        total=masse_civile_totale,
        lignes=tuple(lignes_masse_civile),
    )

    # Variante « usufruit de la totalité » (art. 757) : les descendants ne recueillent que la
    # nue-propriété, valorisée par le barème de l'art. 669 selon l'âge du conjoint usufruitier au
    # décès. La version précédente leur attribuait la pleine propriété — droits surévalués en
    # silence, trouvé en auditant l'écran de résultat. Sans date de naissance du conjoint, rien
    # n'est deviné : `FaitManquant`, comme pour un bien démembré sans âge d'usufruitier.
    quotite_nue_propriete_conjoint: Fraction | None = None
    usufruitier = next((h for h in variante.heritiers if h.demembrement == "usufruit_total"), None)
    if usufruitier is not None:
        # Un bien dont le défunt n'avait que la nue-propriété : l'usufruit du conjoint ne porterait
        # que sur cette nue-propriété, sans jouissance avant l'extinction du premier usufruit. Son
        # traitement au regard de l'art. 669 (« usufruits ouverts au jour de la mutation ») n'est
        # pas établi par le référentiel : empiler les deux barèmes serait une approximation
        # silencieuse — trouvé par la vérification indépendante de l'usufruit du conjoint.
        nue_propriete_du_defunt = [
            b.ref
            for b in graphe.biens
            if b.proprietaire == defunt
            and b.demembrement is not None
            and b.demembrement.role_defunt == "nu_proprietaire"
        ]
        if nue_propriete_du_defunt:
            raise ConfigurationNonGeree(
                "le conjoint recueille l'usufruit de la totalité alors que le défunt n'avait que "
                "la nue-propriété d'un bien : la valorisation de ce double démembrement (CGI art. "
                "669) n'est pas couverte par le simulateur"
            )
        personne_conjoint = graphe.personnes.get(usufruitier.ref)
        naissance = personne_conjoint.date_naissance if personne_conjoint is not None else None
        if naissance is None:
            raise FaitManquant(
                code="date_naissance_conjoint",
                fondement_article=_ARTICLE_USUFRUIT,
                message=(
                    f"le conjoint {usufruitier.ref!r} recueille l'usufruit de la totalité : la "
                    "nue-propriété des descendants se valorise selon son âge au décès (barème de "
                    "l'art. 669), qui ne peut être calculé sans sa date de naissance"
                ),
                ref=usufruitier.ref,
            )
        age = age_revolu(naissance, as_of)
        quotite_usufruit = ref.quotite_usufruit(age, as_of)
        quotite_nue_propriete_conjoint = Fraction(1) - quotite_usufruit
        lignes.append(
            LigneCalcul(
                libelle=f"Usufruit du conjoint ({age} ans au décès) : {quotite_usufruit} de la "
                "pleine propriété",
                montant=actif_net
                * Decimal(quotite_usufruit.numerator)
                / Decimal(quotite_usufruit.denominator),
                operation="demembrement",
                article=_ARTICLE_USUFRUIT,
                article_version=as_of,
                detail=f"{euros(actif_net)} € x {quotite_usufruit} ; la nue-propriété des "
                "descendants "
                f"vaut donc {quotite_nue_propriete_conjoint} de la masse.",
            )
        )

    parts_brutes: dict[Ref, Decimal] = {}
    for heritier in variante.heritiers:
        if heritier.demembrement == "usufruit_total":
            continue  # droit sur l'ensemble de la masse, pas une part du capital — voir docstring
        quote_part = heritier.quote_part
        if heritier.demembrement == "nue_propriete" and quotite_nue_propriete_conjoint is not None:
            quote_part = quote_part * quotite_nue_propriete_conjoint
        montant = actif_net * Decimal(quote_part.numerator) / Decimal(quote_part.denominator)
        parts_brutes[heritier.ref] = montant
        lignes.append(
            LigneCalcul(
                # Application en euros de la quote-part que R1 a déjà établie et fondée
                # (`heritier.fondement_article`) — R2 ne recalcule jamais une dévolution, il ne
                # fait que la valoriser (voir docstring de `liquider`).
                libelle=f"Part brute de {heritier.ref}",
                montant=montant,
                operation="constat",
                article=heritier.fondement_article,
                article_version=as_of,
                detail=f"{euros(actif_net)} € x {quote_part}",
            )
        )

    return Liquidation(
        masse_civile=masse_civile,
        masse_partageable=actif_net,
        parts_brutes=parts_brutes,
        lignes=tuple(lignes),
    )


def _reunion_fictive_donations(donations: tuple[Donation, ...], defunt: Ref) -> Decimal:
    """Toutes les donations consenties par `defunt`, sans limite de temps (art. 922, ADR-013) — à
    la valeur nominale de la donation (les donations des 9 cas du POC sont des sommes d'argent ;
    la réévaluation d'un bien dont la valeur a changé depuis la donation est hors périmètre)."""
    return sum((d.montant for d in donations if d.consentie_par == defunt), start=Decimal("0"))
