"""R3 — le résolveur fiscal. Aucun LLM ici. Produit les droits dus par bénéficiaire, chaque
`LigneCalcul` portant sa référence d'article (NFR Explicabilité, CDC §2.7).

Trois sources de transmission, traitées séparément puis combinées (décision D6 : l'assurance-vie
« suit sa propre chaîne », hors succession) :
1. les héritiers civils (dévolution R1 + masse partageable R2) ;
2. les legs testamentaires (`EntreeCas.legs`, hors dévolution ab intestat — cas 12) ;
3. les bénéficiaires d'assurance-vie (`EntreeCas.contrats`, art. 990 I / 757 B).

Les deux premières partagent le même mécanisme (abattement lié au lien de parenté, rappel fiscal
des quinze ans, barème progressif) via `_calculer_droits_transmission` ; l'assurance-vie a son
propre calcul, sui generis, pour la part qui relève de l'art. 990 I — la part qui relève de
l'art. 757 B, elle, rejoint ce même mécanisme une fois son propre abattement déduit (le texte le
prévoit explicitement : l'excédent est « ajouté aux autres biens du défunt »).

Arrondi (décision D10) : appliqué une seule fois, sur le montant final de droits dus par
bénéficiaire — jamais tranche par tranche. Les `LigneCalcul` intermédiaires portent donc leur
valeur exacte, non arrondie : arrondir chaque tranche puis sommer les arrondis peut diverger du
résultat obtenu en arrondissant une fois la somme exacte, et l'art. 990 I introduit un taux à
quatre décimales (31,25 %) qui rend cet écart possible dès qu'un montant n'est pas rond.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_UP, Decimal
from fractions import Fraction

from devolu.domain.case.models import Contrat, FamilyGraph, Prime
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.referentiel.models import Bareme, RegleArrondi
from devolu.domain.resolvers.r1_devolution import DevolutionVariante
from devolu.domain.resolvers.r2_liquidation import Liquidation
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref
from devolu.ports.referentiel import ReferentielReader

_MODES_ARRONDI = {
    "half_up": ROUND_HALF_UP,
    "half_even": ROUND_HALF_EVEN,
    "down": ROUND_DOWN,
    "up": ROUND_UP,
}

_AGE_SEUIL_ASSURANCE_VIE = 70


@dataclass(frozen=True, slots=True)
class DroitsHeritier:
    heritier_ref: Ref
    lien_parente: str
    part_brute: Decimal
    abattement_residuel: Decimal
    part_taxable: Decimal
    droits_dus: Decimal
    lignes: tuple[LigneCalcul, ...]


@dataclass(frozen=True, slots=True)
class Fiscalite:
    # Base fiscale du cas (art. 784) : actif net + donations rappelables (< 15 ans) + legs — avant
    # tout abattement individuel. Distincte de `MasseCivile.total` (art. 922, R2) : celle-ci réunit
    # *toutes* les donations sans limite de temps et sert la réserve, pas la fiscalité (D6).
    assiette_fiscale: Decimal
    par_heritier: tuple[DroitsHeritier, ...]
    total: Decimal
    lignes: tuple[LigneCalcul, ...]


def _arrondir(montant: Decimal, regle: RegleArrondi) -> Decimal:
    return montant.quantize(regle.unite, rounding=_MODES_ARRONDI[regle.mode])


# Espace fine insécable (U+202F) : le séparateur de milliers typographique français.
_ESPACE_FINE = chr(0x202F)


def _euros(montant: Decimal) -> str:
    """« 8 072 », « 87 500,5 » : écriture française d'un montant pour un libellé — à partir du
    `Decimal` exact, jamais d'un `float`, et sans arrondir ce que la valeur ne dit pas."""
    entier, _, decimales = format(montant.normalize(), "f").partition(".")
    signe = "-" if entier.startswith("-") else ""
    chiffres = entier.lstrip("-")
    groupes: list[str] = []
    while chiffres:
        groupes.insert(0, chiffres[-3:])
        chiffres = chiffres[:-3]
    texte = signe + _ESPACE_FINE.join(groupes or ["0"])
    return f"{texte},{decimales}" if decimales else texte


def _pourcentage(taux: Decimal) -> str:
    """0.05 → « 5 », 0.3125 → « 31,25 »."""
    return format((taux * 100).normalize(), "f").replace(".", ",")


def _appliquer_bareme(
    assiette: Decimal, bareme: Bareme, as_of: date
) -> tuple[Decimal, list[LigneCalcul]]:
    """Le barème progressif, tranche par tranche, chaque tranche produisant sa `LigneCalcul` (CDC
    §2.7) — valeurs exactes, non arrondies (voir docstring du module : un seul point d'arrondi, en
    aval). `assiette` est déjà nette d'abattement."""
    if assiette <= 0:
        return Decimal("0"), []
    lignes: list[LigneCalcul] = []
    total = Decimal("0")
    for tranche in sorted(bareme.tranches, key=lambda t: t.rang):
        if assiette <= tranche.borne_inf:
            break
        haut = assiette if tranche.borne_sup is None else min(assiette, tranche.borne_sup)
        montant_tranche = haut - tranche.borne_inf
        if montant_tranche <= 0:
            continue
        droits_tranche = montant_tranche * tranche.taux
        total += droits_tranche
        taux = _pourcentage(tranche.taux)
        libelle = (
            f"Tranche au-delà de {_euros(tranche.borne_inf)} € à {taux} %"
            if tranche.borne_sup is None
            else f"Tranche de {_euros(tranche.borne_inf)} à {_euros(tranche.borne_sup)} € "
            f"à {taux} %"
        )
        lignes.append(
            LigneCalcul(
                libelle=libelle,
                montant=droits_tranche,
                operation="tranche",
                article=bareme.article_code,
                article_version=as_of,
                detail=f"{_euros(montant_tranche)} € taxés à {taux} %",
            )
        )
    return total, lignes


def _rappelable(date_donation: date, as_of: date) -> bool:
    """Une donation est rappelable si elle date de moins de quinze ans (CGI art. 784) : le jour
    même des quinze ans, elle cesse de l'être (ADR-012 : « au-delà de quinze ans » est inclusif de
    ce jour)."""
    try:
        limite = date_donation.replace(year=date_donation.year + 15)
    except ValueError:
        # 29 février dont l'année +15 n'est pas bissextile — même convention que age_revolu.
        limite = date_donation.replace(year=date_donation.year + 15, day=28)
    return as_of < limite


def classifier_lien_parente(graphe: FamilyGraph, donateur: Ref, beneficiaire: Ref) -> str:
    """Détermine le lien de parenté entre `donateur` et `beneficiaire` pour la recherche
    d'abattement/barème — utilisé pour les legs et les bénéficiaires d'assurance-vie, qui
    n'arrivent pas déjà étiquetés par R1 (contrairement aux héritiers civils, dont le
    `lien_parente` est fixé par la dévolution elle-même).

    Périmètre du POC : enfant, conjoint, partenaire de PACS, frère/sœur (parent commun avec le
    donateur) et neveu/nièce (un parent du bénéficiaire est frère ou sœur du donateur) sont
    distingués — ces deux derniers via le graphe (`parents_de`), pas devinés : le référentiel les
    charge et les vérifie depuis la phase P3 (`abattement_frere_soeur`, `bareme_freres_soeurs`,
    `abattement_neveu_niece`), il serait donc faux de les faire retomber sur `"autre"` (60 % dès le
    premier euro) simplement parce qu'aucun des 9 cas ne les exerce — trouvé par la vérification
    indépendante de la phase L5 (ROUGE) : un legs à une sœur était surtaxé de 23 656 € faute de
    cette détection. Un parent éloigné (au-delà de neveu/nièce) reste hors périmètre et retombe sur
    `"autre"`, ce qui reste une approximation non signalée pour ce cas précis — voir
    `.claude/TODO.md`, L5, pour son extension."""
    if beneficiaire in graphe.enfants_de.get(donateur, ()):
        return "enfant"
    lien_conjoint = graphe.conjoint_de(donateur)
    if lien_conjoint is not None and beneficiaire in (lien_conjoint.epoux_a, lien_conjoint.epoux_b):
        return "conjoint"
    if graphe.partenaire_pacs_de(donateur) == beneficiaire:
        return "partenaire_pacs"

    parents_donateur = set(graphe.parents_de.get(donateur, ()))
    parents_beneficiaire = set(graphe.parents_de.get(beneficiaire, ()))
    if parents_donateur and parents_donateur & parents_beneficiaire:
        return "frere_soeur"
    for parent in parents_beneficiaire:
        parents_du_parent = set(graphe.parents_de.get(parent, ()))
        if parents_donateur and parents_donateur & parents_du_parent:
            return "neveu_niece"

    return "autre"


def _calculer_droits_transmission(
    graphe: FamilyGraph,
    donateur: Ref,
    beneficiaire: Ref,
    lien_parente: str,
    part_brute: Decimal,
    as_of: date,
    ref: ReferentielReader,
    arrondi: RegleArrondi,
    fraction_abattement: Fraction = Fraction(1),
    souche: Ref | None = None,
) -> DroitsHeritier:
    """Le calcul partagé par les héritiers civils, les legs et la fraction d'assurance-vie qui
    rejoint le régime successoral ordinaire (art. 757 B, une fois son propre abattement déduit) :
    exonération totale, sinon abattement (cumulé avec le handicap le cas échéant), rappel fiscal
    des donations antérieures de moins de quinze ans (ADR-012 : sur l'abattement *et* les
    tranches), puis barème progressif.

    `fraction_abattement` : la part de l'abattement du lien de parenté qui revient à ce
    bénéficiaire quand il vient **par représentation** (CGI art. 779, I, al. 2 : « Entre les
    représentants des enfants prédécédés ou renonçants, cet abattement se divise d'après les règles
    de la dévolution légale » ; BOFiP BOI-ENR-DMTG-10-50-20, § 70). Elle ne touche **que**
    l'abattement du lien — l'abattement handicap (art. 779, II) est personnel et reste entier.
    Aucun arrondi ici (décision D10 : un seul point d'arrondi, sur les droits dus) — 100 000 € x 1/3
    garde sa valeur exacte.

    Le rappel fiscal ci-dessous ne porte que sur les donations reçues par le bénéficiaire lui-même.
    Les configurations où la représentation croise une donation antérieure ne sont **pas**
    calculées : `_verifier_representation_calculable` les signale avant d'arriver ici, parce que
    le droit y est incertain — voir sa docstring.
    """
    exoneration = ref.exoneration(lien_parente, as_of)
    if exoneration is not None:
        ligne = LigneCalcul(
            libelle=exoneration.libelle,
            montant=Decimal("0"),
            operation="exoneration",
            article=exoneration.article_code,
            article_version=as_of,
            detail=f"{beneficiaire} est exonéré de droits de succession ({lien_parente}).",
        )
        return DroitsHeritier(
            heritier_ref=beneficiaire,
            lien_parente=lien_parente,
            part_brute=part_brute,
            # Rien n'est consommé : la totalité de la part échappe à l'impôt (pas seulement à un
            # abattement théorique) — voir eval/cases/01-socle.json, conjoint exonéré.
            abattement_residuel=part_brute,
            part_taxable=Decimal("0"),
            droits_dus=Decimal("0"),
            lignes=(ligne,),
        )

    abattement = ref.abattement(lien_parente, as_of)
    abattement_theorique = abattement.montant if abattement is not None else Decimal("0")
    lignes: list[LigneCalcul] = [
        LigneCalcul(
            libelle=f"Abattement théorique ({lien_parente})",
            montant=abattement_theorique,
            operation="abattement",
            article=abattement.article_code if abattement is not None else "—",
            article_version=as_of,
            detail=f"Abattement prévu pour le lien de parenté « {lien_parente} » avec le défunt.",
        )
    ]
    if abattement is not None and fraction_abattement != 1:
        abattement_theorique = (
            abattement.montant
            * Decimal(fraction_abattement.numerator)
            / Decimal(fraction_abattement.denominator)
        )
        lignes.append(
            LigneCalcul(
                libelle="Abattement partagé entre les représentants de la souche",
                montant=abattement_theorique,
                operation="abattement",
                # Même article que la ligne précédente (CGI art. 779, I), dont c'est le second
                # alinéa : code du référentiel réutilisé tel quel, l'alinéa va dans le détail.
                article=abattement.article_code,
                article_version=as_of,
                detail=(
                    f"{abattement.montant} € x {fraction_abattement} — art. 779, I, al. 2 : "
                    f"l'abattement de l'enfant représenté ({souche}) se divise entre ses "
                    "représentants d'après les règles de la dévolution légale. Valeur exacte, "
                    "l'arrondi ne porte que sur les droits dus (décision D10)."
                ),
            )
        )

    personne = graphe.personnes.get(beneficiaire)
    if (
        personne is not None
        and personne.handicap
        and abattement is not None
        and "abattement_handicap" in abattement.cumulable_avec
    ):
        abattement_handicap = ref.abattement("handicap", as_of)
        if abattement_handicap is not None:
            abattement_theorique += abattement_handicap.montant
            lignes.append(
                LigneCalcul(
                    libelle="Abattement handicap (cumulable)",
                    montant=abattement_handicap.montant,
                    operation="abattement",
                    article=abattement_handicap.article_code,
                    article_version=as_of,
                    detail=f"Cumulable avec l'abattement {lien_parente!r} (art. 779, II).",
                )
            )

    bareme = ref.bareme(lien_parente, as_of)
    donations_beneficiaire = [
        d for d in graphe.donations if d.consentie_par == donateur and d.consentie_a == beneficiaire
    ]
    donations_rappelables = [d for d in donations_beneficiaire if _rappelable(d.date, as_of)]
    montant_rappele = sum((d.montant for d in donations_rappelables), start=Decimal("0"))

    if montant_rappele > 0:
        for donation in donations_rappelables:
            lignes.append(
                LigneCalcul(
                    libelle=f"Donation du {donation.date.isoformat()} rappelée (< 15 ans)",
                    montant=donation.montant,
                    operation="rappel",
                    article="CGI art. 784",
                    article_version=as_of,
                    detail=f"Donation {donation.ref} — fenêtre glissante de 15 ans, non écoulée.",
                )
            )
        abattement_residuel = max(abattement_theorique - montant_rappele, Decimal("0"))
        lignes.append(
            LigneCalcul(
                libelle="Abattement résiduel (théorique - donations rappelées)",
                montant=abattement_residuel,
                operation="rappel",
                article="CGI art. 784",
                article_version=as_of,
                detail=f"{abattement_theorique} € - {montant_rappele} €",
            )
        )
        assiette_cumulee = max(montant_rappele + part_brute - abattement_theorique, Decimal("0"))
        droits_globaux, lignes_globales = _appliquer_bareme(assiette_cumulee, bareme, as_of)
        lignes.append(
            LigneCalcul(
                libelle="Assiette cumulée (donations rappelées + part actuelle - abattement), "
                "taxée depuis la tranche 0",
                montant=assiette_cumulee,
                operation="rappel",
                article="CGI art. 784",
                article_version=as_of,
                detail=f"{montant_rappele} € + {part_brute} € - {abattement_theorique} €",
            )
        )
        lignes.extend(lignes_globales)
        assiette_donation_seule = max(montant_rappele - abattement_theorique, Decimal("0"))
        droits_deja_dus, _ = _appliquer_bareme(assiette_donation_seule, bareme, as_of)
        lignes.append(
            LigneCalcul(
                libelle="Droits déjà dus sur les donations rappelées seules (crédit)",
                montant=droits_deja_dus,
                operation="rappel",
                article="CGI art. 784",
                article_version=as_of,
                detail=f"Barème appliqué à {assiette_donation_seule} € (donations - abattement).",
            )
        )
        droits_dus_brut = droits_globaux - droits_deja_dus
        lignes.append(
            LigneCalcul(
                libelle="Droits dus aujourd'hui (droits sur assiette cumulée - déjà dus)",
                montant=_arrondir(droits_dus_brut, arrondi),
                operation="rappel",
                article="CGI art. 784",
                article_version=as_of,
                detail=f"{droits_globaux} € - {droits_deja_dus} €",
            )
        )
        part_taxable = max(part_brute - abattement_residuel, Decimal("0"))
        droits_dus = _arrondir(droits_dus_brut, arrondi)
    else:
        abattement_residuel = abattement_theorique
        part_taxable = max(part_brute - abattement_theorique, Decimal("0"))
        droits_dus_brut, lignes_tranches = _appliquer_bareme(part_taxable, bareme, as_of)
        lignes.extend(lignes_tranches)
        droits_dus = _arrondir(droits_dus_brut, arrondi)

    return DroitsHeritier(
        heritier_ref=beneficiaire,
        lien_parente=lien_parente,
        part_brute=part_brute,
        abattement_residuel=abattement_residuel,
        part_taxable=part_taxable,
        droits_dus=droits_dus,
        lignes=tuple(lignes),
    )


def _apres_70(prime: Prime) -> bool:
    return prime.age_souscripteur_au_versement >= _AGE_SEUIL_ASSURANCE_VIE


def _droits_assurance_vie_contrat(
    graphe: FamilyGraph,
    contrat: Contrat,
    as_of: date,
    ref: ReferentielReader,
    arrondi: RegleArrondi,
) -> list[tuple[DroitsHeritier, bool]]:
    """Éclate un contrat entre les articles 990 I (primes avant 70 ans, par bénéficiaire) et 757 B
    (primes après 70 ans, abattement global réparti au prorata) — un même contrat peut relever des
    deux à la fois (cas 09). Répartition égale entre bénéficiaires (limite POC documentée dans
    `eval/schema.py`, `Contrat.beneficiaires` — aucune quote-part explicite par bénéficiaire).

    La fraction 757 B qui excède son propre abattement rejoint le régime successoral ordinaire du
    bénéficiaire (le texte le prévoit explicitement) — elle repasse donc par
    `_calculer_droits_transmission`, avec son propre abattement de ligne directe/conjoint/etc. Le
    booléen retourné avec chaque résultat indique si cette fraction excédentaire est réellement non
    nulle (`taxable_757b > 0`) — c'est-à-dire si ce bénéficiaire consomme vraiment une part de
    l'abattement successoral partagé avec les autres canaux (succession civile, legs), utilisé par
    `calculer_droits` pour détecter une collision sans faux positif (correctif ROUGE, phase L5)."""
    n_beneficiaires = len(contrat.beneficiaires)
    if n_beneficiaires == 0:
        return []

    total_avant_70 = sum(
        (p.montant for p in contrat.primes if not _apres_70(p)), start=Decimal("0")
    )
    total_apres_70 = sum((p.montant for p in contrat.primes if _apres_70(p)), start=Decimal("0"))

    abattement_990i = ref.abattement("assurance_vie_990i", as_of)
    bareme_990i = ref.bareme("assurance_vie_990i", as_of)
    abattement_757b = ref.abattement("assurance_vie_757b", as_of)

    resultats: list[tuple[DroitsHeritier, bool]] = []
    for beneficiaire in contrat.beneficiaires:
        lignes: list[LigneCalcul] = []
        part_990i = Decimal("0")
        taxable_990i = Decimal("0")
        droits_990i_brut = Decimal("0")
        abattement_990i_montant = Decimal("0")
        residuel_990i = Decimal("0")

        if total_avant_70 > 0 and abattement_990i is not None:
            part_990i = total_avant_70 / n_beneficiaires
            abattement_990i_montant = abattement_990i.montant
            residuel_990i = max(abattement_990i_montant - part_990i, Decimal("0"))
            taxable_990i = max(part_990i - abattement_990i_montant, Decimal("0"))
            lignes.append(
                LigneCalcul(
                    libelle="Primes versées avant 70 ans (art. 990 I)",
                    montant=part_990i,
                    operation="constat",
                    article=abattement_990i.article_code,
                    article_version=as_of,
                    detail=f"{total_avant_70} € / {n_beneficiaires} bénéficiaire(s)",
                )
            )
            lignes.append(
                LigneCalcul(
                    libelle="Abattement art. 990 I (par bénéficiaire)",
                    montant=abattement_990i_montant,
                    operation="abattement",
                    article=abattement_990i.article_code,
                    article_version=as_of,
                    detail="152 500 € par bénéficiaire, indépendant du lien de parenté.",
                )
            )
            droits_990i_brut, lignes_990i = _appliquer_bareme(taxable_990i, bareme_990i, as_of)
            lignes.extend(lignes_990i)

        part_757b = Decimal("0")
        taxable_757b = Decimal("0")
        abattement_757b_prorata = Decimal("0")
        residuel_757b = Decimal("0")
        droits_757b_transmission: DroitsHeritier | None = None

        if total_apres_70 > 0 and abattement_757b is not None:
            part_757b = total_apres_70 / n_beneficiaires
            abattement_757b_prorata = abattement_757b.montant / n_beneficiaires
            residuel_757b = max(abattement_757b_prorata - part_757b, Decimal("0"))
            taxable_757b = max(part_757b - abattement_757b_prorata, Decimal("0"))
            lignes.append(
                LigneCalcul(
                    libelle="Primes versées après 70 ans (art. 757 B)",
                    montant=part_757b,
                    operation="constat",
                    article=abattement_757b.article_code,
                    article_version=as_of,
                    detail=f"{total_apres_70} € / {n_beneficiaires} bénéficiaire(s)",
                )
            )
            lignes.append(
                LigneCalcul(
                    libelle="Abattement art. 757 B (global, réparti au prorata)",
                    montant=abattement_757b_prorata,
                    operation="abattement",
                    article=abattement_757b.article_code,
                    article_version=as_of,
                    detail=f"30 500 € / {n_beneficiaires} bénéficiaire(s) de ce contrat.",
                )
            )
            lien = classifier_lien_parente(graphe, contrat.souscripteur, beneficiaire)
            droits_757b_transmission = _calculer_droits_transmission(
                graphe, contrat.souscripteur, beneficiaire, lien, taxable_757b, as_of, ref, arrondi
            )
            lignes.append(
                LigneCalcul(
                    libelle=(
                        f"Fraction taxable 757 B ({taxable_757b} €), rejoint le régime "
                        "successoral ordinaire du bénéficiaire"
                    ),
                    montant=taxable_757b,
                    operation="constat",
                    article="CGI art. 757 B",
                    article_version=as_of,
                    detail="« ajoutée aux autres biens du défunt reçus par le bénéficiaire ».",
                )
            )
            lignes.extend(droits_757b_transmission.lignes)

        droits_757b_final = (
            droits_757b_transmission.droits_dus
            if droits_757b_transmission is not None
            else Decimal("0")
        )
        lien_final = (
            droits_757b_transmission.lien_parente
            if droits_757b_transmission is not None
            else classifier_lien_parente(graphe, contrat.souscripteur, beneficiaire)
        )

        resultats.append(
            (
                DroitsHeritier(
                    heritier_ref=beneficiaire,
                    lien_parente=f"bénéficiaire assurance-vie ({lien_final})",
                    part_brute=part_990i + part_757b,
                    abattement_residuel=residuel_990i + residuel_757b,
                    part_taxable=taxable_990i + taxable_757b,
                    droits_dus=_arrondir(droits_990i_brut, arrondi) + droits_757b_final,
                    lignes=tuple(lignes),
                ),
                taxable_757b > 0,
            )
        )
    return resultats


def _assiette_fiscale(
    graphe: FamilyGraph, defunt: Ref, as_of: date, actif_net: Decimal
) -> tuple[Decimal, list[LigneCalcul]]:
    """La base fiscale du cas (CGI art. 784) : l'actif net successoral, augmenté des donations
    rappelables (< 15 ans) et des legs — avant tout abattement individuel. Symétrique de
    `MasseCivile.total` (art. 922, R2), mais bornée par la fenêtre de quinze ans du rappel fiscal
    plutôt que sans limite (D6) ; les legs y entrent (ils sont fiscalement transmis) alors qu'ils
    n'entrent pas dans la masse civile (hors périmètre POC pour le calcul de la réserve, voir
    `domain.case.models.Legs`)."""
    donations_rappelables = sum(
        (
            d.montant
            for d in graphe.donations
            if d.consentie_par == defunt and _rappelable(d.date, as_of)
        ),
        start=Decimal("0"),
    )
    legs_montant = sum(
        (legs.montant for legs in graphe.legs if legs.consenti_par == defunt), start=Decimal("0")
    )
    total = actif_net + donations_rappelables + legs_montant
    lignes = [
        LigneCalcul(
            libelle="Assiette fiscale (actif net + donations rappelables + legs)",
            montant=total,
            operation="constat",
            article="CGI art. 784",
            article_version=as_of,
            detail=(
                f"{actif_net} € + {donations_rappelables} € (donations < 15 ans) + "
                f"{legs_montant} € (legs)"
            ),
        )
    ]
    return total, lignes


def _verifier_pas_de_canal_partage(
    beneficiaires_par_canal: dict[str, list[tuple[Ref, str]]],
    as_of: date,
    ref: ReferentielReader,
) -> None:
    """Chaque canal de transmission qui passe par `_calculer_droits_transmission` (succession
    civile, legs, excédent 757 B de l'assurance-vie) attribue son propre abattement plein, sans
    savoir ce qu'un autre canal a déjà accordé au même bénéficiaire — alors que ces canaux
    partagent en réalité un seul et même abattement par lien de parenté (art. 757 B : l'excédent
    est « ajouté aux autres biens du défunt », donc soumis au même abattement, pas à un second).
    Additionner les canaux sans les faire communiquer sous-évaluerait les droits dus — trouvé par
    la vérification indépendante de la phase L5 (ROUGE). En l'absence d'un partage d'abattement
    implémenté, un bénéficiaire sur plus d'un canal est donc signalé, jamais calculé faux en
    silence (NFR « aveu d'ignorance »).

    `beneficiaires_par_canal` ne contient déjà que les contributions réellement non nulles (un
    canal à `part_brute == 0` — masse civile vide, prime après 70 ans sous l'abattement 757 B —
    ne consomme rien et ne peut donc pas entrer en collision, voir `calculer_droits`) : c'est là le
    premier correctif de cette vérification-ci (deuxième vérification indépendante, phase L5) —
    la première version comptait le canal 757 B dès qu'une prime existait, pas seulement quand sa
    fraction taxable l'était, ce qui bloquait à tort des cas parfaitement calculables (une prime
    modeste après 70 ans sous l'abattement, combinée à une succession civile ordinaire).

    Un bénéficiaire totalement exonéré (conjoint, partenaire de PACS — art. 796-0 bis) ne consomme
    non plus aucun abattement quel que soit le nombre de canaux : exclu ici par appel de
    `ref.exoneration`, pas seulement compté — même correctif, même vérification."""
    canaux_par_beneficiaire: dict[Ref, list[str]] = {}
    for canal, entrees in beneficiaires_par_canal.items():
        for beneficiaire, lien in entrees:
            if ref.exoneration(lien, as_of) is not None:
                continue
            canaux_par_beneficiaire.setdefault(beneficiaire, []).append(canal)

    for beneficiaire, canaux in canaux_par_beneficiaire.items():
        if len(canaux) > 1:
            raise ConfigurationNonGeree(
                f"{beneficiaire!r} reçoit par plusieurs canaux qui partagent le même abattement "
                f"successoral ({', '.join(canaux)}) : le partage de l'abattement entre ces canaux "
                "n'est pas implémenté (voir eval/cases/09-assurance-vie-eclatee.json, note) — les "
                "calculer séparément sous-évaluerait les droits dus."
            )


def _representes_de(graphe: FamilyGraph, representant: Ref, souche: Ref) -> set[Ref]:
    """Les personnes que `representant` représente : l'auteur de la souche et, sur plusieurs
    générations, chaque ascendant prédécédé intercalé (cas 04 : Nina représente Tom, qui
    représente Bruno). Parcours borné par `vus` : un graphe incohérent ne boucle jamais."""
    representes: set[Ref] = set()
    a_visiter = list(graphe.parents_de.get(representant, ()))
    vus: set[Ref] = set()
    while a_visiter:
        parent = a_visiter.pop()
        if parent in vus:
            continue
        vus.add(parent)
        personne = graphe.personnes.get(parent)
        if personne is None or personne.vivant:
            continue
        representes.add(parent)
        if parent != souche:
            a_visiter.extend(graphe.parents_de.get(parent, ()))
    return representes


def _verifier_representation_calculable(
    graphe: FamilyGraph,
    defunt: Ref,
    variante: DevolutionVariante,
    as_of: date,
    ref: ReferentielReader,
) -> None:
    """Signale — sans les calculer — les configurations de représentation où le droit est
    incertain ou non implémenté (CLAUDE.md : « une configuration non couverte est signalée, jamais
    approximée »). Toutes ont été relevées par la vérification indépendante de la division de
    l'abattement (CGI art. 779, I, al. 2).

    1. **Donation du défunt à un représenté** (moins de quinze ans). La doctrine administrative en
       tient compte contre les représentants : « Lorsqu'un bénéficiaire est appelé à une
       succession par l'effet de la représentation, il convient de tenir compte, pour déterminer
       le montant de l'abattement restant disponible, des abattements dont son auteur a pu
       bénéficier antérieurement en raison de transmissions provenant du même disposant. »
       (BOI-ENR-DMTG-10-50-50, 11/07/2023, § 110 — vérifié sur la page publiée). En sens
       contraire, Cass. com., 8 juillet 2026 (ECLI:FR:CCASS:2026:CO00379, FS-B) juge que les
       donations consenties à un héritier **renonçant** ne sont pas opposables à ses
       représentants pour le barème, l'art. 784 ne visant que les donataires, héritiers ou
       légataires eux-mêmes. L'arrêt ne tranche ni le prédécès — seul cas que ce moteur
       modélise — ni l'abattement. L'écart entre les deux lectures atteint 20 000 € de droits sur
       un exemple simple : trancher en silence serait approximer.
    2. **Donation du défunt à un représentant lui-même** (moins de quinze ans). Le petit-enfant
       donataire a bénéficié à l'époque de l'abattement propre aux petits-enfants (art. 790 B),
       pas de celui de l'art. 779, I : l'imputation de cette donation sur sa fraction
       d'abattement de représentant n'est pas établie.
    3. **Fraction d'abattement inférieure au plancher de l'art. 788, IV** (1 594 €), possible avec
       un grand nombre de représentants : l'application de ce plancher en ligne directe, par
       représentation d'un prédécédé, n'est pas établie non plus.

    Un représentant sans souche renseignée est enfin une incohérence de R1 : jamais laissée
    passer vers un abattement entier par défaut."""
    representants = [h for h in variante.heritiers if h.represente]
    if not representants:
        return

    for heritier in representants:
        if heritier.souche is None:
            raise ConfigurationNonGeree(
                f"{heritier.ref!r} vient par représentation sans souche identifiée : impossible "
                "de déterminer la part d'abattement qui lui revient (CGI art. 779, I, al. 2)."
            )

    donations_rappelables = [
        d for d in graphe.donations if d.consentie_par == defunt and _rappelable(d.date, as_of)
    ]
    if donations_rappelables:
        for heritier in representants:
            assert heritier.souche is not None  # garanti par la boucle ci-dessus
            representes = _representes_de(graphe, heritier.ref, heritier.souche)
            for donation in donations_rappelables:
                if donation.consentie_a in representes:
                    raise ConfigurationNonGeree(
                        f"donation du {donation.date.isoformat()} consentie à "
                        f"{donation.consentie_a!r}, représenté(e) par {heritier.ref!r} : "
                        "son effet sur l'abattement des représentants est incertain (BOFiP "
                        "BOI-ENR-DMTG-10-50-50 § 110, contra Cass. com. 8 juillet 2026 "
                        "ECLI:FR:CCASS:2026:CO00379, pour un renonçant) — non calculé plutôt "
                        "qu'approximé."
                    )
                if donation.consentie_a == heritier.ref:
                    raise ConfigurationNonGeree(
                        f"donation du {donation.date.isoformat()} consentie à "
                        f"{heritier.ref!r}, qui vient par représentation : son imputation sur la "
                        "fraction d'abattement de représentant (CGI art. 779, I, al. 2), alors "
                        "qu'elle a relevé de l'art. 790 B, n'est pas établie — non calculé."
                    )

    plancher = ref.abattement("autre", as_of)
    if plancher is None:
        return
    quote_part_par_souche: dict[Ref, Fraction] = {}
    for heritier in representants:
        assert heritier.souche is not None
        quote_part_par_souche[heritier.souche] = (
            quote_part_par_souche.get(heritier.souche, Fraction(0)) + heritier.quote_part
        )
    for heritier in representants:
        assert heritier.souche is not None
        abattement = ref.abattement(heritier.lien_parente, as_of)
        if abattement is None:
            continue
        fraction = heritier.quote_part / quote_part_par_souche[heritier.souche]
        part = abattement.montant * Decimal(fraction.numerator) / Decimal(fraction.denominator)
        if part < plancher.montant:
            raise ConfigurationNonGeree(
                f"la part d'abattement de {heritier.ref!r} ({part} €, soit {fraction} de "
                f"l'abattement de la souche) est inférieure au plancher de l'art. 788, IV "
                f"({plancher.montant} €) : l'application de ce plancher à un représentant en "
                "ligne directe n'est pas établie — non calculé."
            )


def calculer_droits(
    graphe: FamilyGraph,
    defunt: Ref,
    as_of: date,
    ref: ReferentielReader,
    variante: DevolutionVariante | None = None,
    liquidation: Liquidation | None = None,
) -> Fiscalite:
    """Calcule les droits dus par bénéficiaire, toutes sources confondues. `variante`/`liquidation`
    sont `None` quand le cas ne comporte aucune dévolution civile résolue (ex. cas 09, 12 : un
    contrat d'assurance-vie ou un legs isolés — voir décision D6, l'assurance-vie ne dépend jamais
    d'une dévolution civile pour exister)."""
    arrondi = ref.regle_arrondi("droits_succession", as_of)
    resultats: list[DroitsHeritier] = []
    beneficiaires_par_canal: dict[str, list[tuple[Ref, str]]] = {}

    if variante is not None and liquidation is not None:
        _verifier_representation_calculable(graphe, defunt, variante, as_of, ref)
        # CGI art. 779, I, al. 2 : un seul abattement par enfant représenté, divisé entre ses
        # représentants « d'après les règles de la dévolution légale ». Cette répartition, R1 l'a
        # déjà calculée : c'est la part de chaque représentant *au sein* de sa souche — sa
        # `quote_part` rapportée à celle de toute la souche (subdivision récursive comprise,
        # C. civ. art. 753). `souche` désigne l'enfant représenté racine, même sur plusieurs
        # générations (cas 04 : Nina et Léo partagent l'abattement de Bruno, pas celui de Tom).
        quote_part_par_souche: dict[Ref, Fraction] = {}
        for heritier in variante.heritiers:
            if heritier.represente and heritier.souche is not None:
                quote_part_par_souche[heritier.souche] = (
                    quote_part_par_souche.get(heritier.souche, Fraction(0)) + heritier.quote_part
                )

        for heritier in variante.heritiers:
            if heritier.demembrement == "usufruit_total":
                continue  # aucune part de capital à taxer — voir r2_liquidation.liquider
            part_brute = liquidation.parts_brutes.get(heritier.ref, Decimal("0"))
            fraction_abattement = Fraction(1)
            if heritier.represente and heritier.souche is not None:
                fraction_abattement = heritier.quote_part / quote_part_par_souche[heritier.souche]
            resultats.append(
                _calculer_droits_transmission(
                    graphe,
                    defunt,
                    heritier.ref,
                    heritier.lien_parente,
                    part_brute,
                    as_of,
                    ref,
                    arrondi,
                    fraction_abattement=fraction_abattement,
                    souche=heritier.souche,
                )
            )
            if part_brute > 0:
                beneficiaires_par_canal.setdefault("succession civile", []).append(
                    (heritier.ref, heritier.lien_parente)
                )

    for legs in graphe.legs:
        if legs.consenti_par != defunt:
            continue
        lien = classifier_lien_parente(graphe, defunt, legs.consenti_a)
        resultats.append(
            _calculer_droits_transmission(
                graphe, defunt, legs.consenti_a, lien, legs.montant, as_of, ref, arrondi
            )
        )
        if legs.montant > 0:
            beneficiaires_par_canal.setdefault("legs", []).append((legs.consenti_a, lien))

    for contrat in graphe.contrats:
        for droits_av, contribue_au_pool_partage in _droits_assurance_vie_contrat(
            graphe, contrat, as_of, ref, arrondi
        ):
            resultats.append(droits_av)
            if contribue_au_pool_partage:
                lien = classifier_lien_parente(graphe, contrat.souscripteur, droits_av.heritier_ref)
                beneficiaires_par_canal.setdefault(
                    "assurance-vie (art. 757 B, excédent)", []
                ).append((droits_av.heritier_ref, lien))

    _verifier_pas_de_canal_partage(beneficiaires_par_canal, as_of, ref)

    actif_net = liquidation.masse_civile.actif_net if liquidation is not None else Decimal("0")
    assiette, lignes_assiette = _assiette_fiscale(graphe, defunt, as_of, actif_net)

    total = sum((r.droits_dus for r in resultats), start=Decimal("0"))
    return Fiscalite(
        assiette_fiscale=assiette,
        par_heritier=tuple(resultats),
        total=total,
        lignes=tuple(lignes_assiette),
    )
