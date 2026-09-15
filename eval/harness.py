"""Harnais d'évaluation — exécute le jeu de référence à travers R1 + R2 + R3 et produit un rapport
Markdown. Cible de `poe eval` (voir `pyproject.toml`).

Sortie non négociable du jalon L5 (`.claude/TODO.md`, §6, Q6) : les cas au statut `verifie`
doivent tomber exactement (« au centime ») sur le résultat documenté dans `eval/cases/*.json`,
sans aucun appel réseau ni LLM dans le chemin de calcul. Le cas `12-bel-enfant` est au statut
`a_verifier` (voir sa `note` : l'art. 788 III bis dépend d'une vérification Légifrance à confiance
moyenne, ADR-015) — il est calculé et comparé comme les autres, mais **exclu du score** tant que
cette confirmation n'a pas eu lieu (décision Q2/Q3), pour ne jamais présenter un score gonflé par
un cas dont l'issue légale reste incertaine.

`construire_family_graph` duplique volontairement `tests/helpers_golden.py` plutôt que d'en
dépendre : `eval/` reste autonome de `tests/` (voir `eval/schema.py`, en-tête), exactement comme il
l'était déjà d'avance sur `domain/` pendant les phases P1 à P3.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import (
    Bien,
    Contrat,
    Demembrement,
    Donation,
    FamilyGraph,
    Legs,
    LienConjoint,
    LienEnfant,
    Personne,
    Prime,
)
from devolu.domain.errors import ConfigurationNonGeree
from devolu.domain.resolvers.r1_devolution import resoudre_devolution
from devolu.domain.resolvers.r2_liquidation import liquider
from devolu.domain.resolvers.r3_fiscalite import Fiscalite, calculer_droits
from devolu.ports.referentiel import ReferentielReader
from eval.schema import CasEval, EntreeCas

_RACINE_CAS = Path(__file__).parent / "cases"


def charger_cas() -> list[CasEval]:
    """Déjà utilisable dès P1 : charge et valide les 9 cas (voir `tests/eval/test_schema.py`)."""
    return [
        CasEval.model_validate_json(p.read_text(encoding="utf-8"))
        for p in sorted(_RACINE_CAS.glob("*.json"))
    ]


def construire_family_graph(entree: EntreeCas) -> FamilyGraph:
    personnes = {
        p.ref: Personne(ref=p.ref, vivant=p.vivant, handicap=p.handicap)
        for p in entree.famille.personnes
    }
    liens_enfant = tuple(
        LienEnfant(enfant=lien.enfant, parent=lien.parent) for lien in entree.famille.liens_enfant
    )
    liens_conjoint = tuple(
        LienConjoint(epoux_a=lien.epoux_a, epoux_b=lien.epoux_b, regime=lien.regime)
        for lien in entree.famille.liens_conjoint
    )
    biens = tuple(
        Bien(
            ref=b.ref,
            proprietaire=b.proprietaire,
            valeur_pleine_propriete=b.valeur_pleine_propriete,
            propre_ou_commun=b.propre_ou_commun,
            demembrement=(
                Demembrement(
                    role_defunt=b.demembrement.role_defunt,
                    tiers_ref=b.demembrement.tiers_ref,
                    age_usufruitier=b.demembrement.age_usufruitier_a_la_reference,
                )
                if b.demembrement is not None
                else None
            ),
        )
        for b in entree.biens
    )
    donations = tuple(
        Donation(
            ref=d.ref,
            consentie_par=d.consentie_par,
            consentie_a=d.consentie_a,
            date=d.date,
            montant=d.montant,
        )
        for d in entree.donations
    )
    legs = tuple(
        Legs(consenti_par=lg.consenti_par, consenti_a=lg.consenti_a, montant=lg.montant)
        for lg in entree.legs
    )
    contrats = tuple(
        Contrat(
            ref=c.ref,
            souscripteur=c.souscripteur,
            primes=tuple(
                Prime(
                    ref=p.ref,
                    montant=p.montant,
                    date_versement=p.date_versement,
                    age_souscripteur_au_versement=p.age_souscripteur_au_versement,
                )
                for p in c.primes
            ),
            beneficiaires=tuple(c.beneficiaires),
        )
        for c in entree.contrats
    )
    return FamilyGraph(
        personnes=personnes,
        liens_enfant=liens_enfant,
        liens_conjoint=liens_conjoint,
        biens=biens,
        donations=donations,
        legs=legs,
        contrats=contrats,
    )


@dataclass(frozen=True)
class ResultatCas:
    cas: CasEval
    ecarts: tuple[str, ...]

    @property
    def au_centime(self) -> bool:
        return not self.ecarts


def _agreger_par_heritier(fiscalite: Fiscalite) -> dict[str, dict[str, Decimal]]:
    agrege: dict[str, dict[str, Decimal]] = {}
    for dh in fiscalite.par_heritier:
        if dh.part_brute == 0:
            continue
        champs = agrege.setdefault(
            dh.heritier_ref,
            {
                "part_brute": Decimal("0"),
                "abattement_residuel": Decimal("0"),
                "part_taxable": Decimal("0"),
                "droits_dus": Decimal("0"),
            },
        )
        champs["part_brute"] += dh.part_brute
        champs["abattement_residuel"] += dh.abattement_residuel
        champs["part_taxable"] += dh.part_taxable
        champs["droits_dus"] += dh.droits_dus
    return agrege


def evaluer_cas(cas: CasEval, referentiel: ReferentielReader) -> ResultatCas:
    entree = cas.entree
    graphe = construire_family_graph(entree)
    ecarts: list[str] = []

    variante = None
    liquidation = None
    try:
        devolution = resoudre_devolution(
            graphe, entree.defunt, entree.as_of, entree.option_conjoint, referentiel
        )
        variante = devolution.variantes[0]
        liquidation = liquider(graphe, entree.defunt, variante, entree.as_of, referentiel)
    except ConfigurationNonGeree:
        pass

    masse_civile = liquidation.masse_civile.total if liquidation is not None else Decimal("0")
    if masse_civile != cas.attendu.masse_civile:
        ecarts.append(f"masse_civile : {masse_civile} != {cas.attendu.masse_civile}")

    fiscalite = calculer_droits(
        graphe, entree.defunt, entree.as_of, referentiel, variante, liquidation
    )
    if fiscalite.assiette_fiscale != cas.attendu.assiette_fiscale:
        ecarts.append(
            f"assiette_fiscale : {fiscalite.assiette_fiscale} != {cas.attendu.assiette_fiscale}"
        )
    if fiscalite.total != cas.attendu.total_droits:
        ecarts.append(f"total_droits : {fiscalite.total} != {cas.attendu.total_droits}")

    agrege = _agreger_par_heritier(fiscalite)
    for attendu in cas.attendu.droits_par_heritier:
        obtenu = agrege.get(attendu.heritier_ref)
        if obtenu is None:
            ecarts.append(f"{attendu.heritier_ref} : aucun droit calculé")
            continue
        for champ, valeur_attendue in (
            ("part_brute", attendu.part_brute),
            ("abattement_residuel", attendu.abattement_residuel),
            ("part_taxable", attendu.part_taxable),
            ("droits_dus", attendu.droits_dus),
        ):
            if obtenu[champ] != valeur_attendue:
                ecarts.append(
                    f"{attendu.heritier_ref}.{champ} : {obtenu[champ]} != {valeur_attendue}"
                )

    return ResultatCas(cas=cas, ecarts=tuple(ecarts))


def generer_rapport(resultats: list[ResultatCas]) -> str:
    lignes = ["# Rapport `poe eval`", ""]
    verifies = [r for r in resultats if r.cas.statut == "verifie"]
    a_verifier = [r for r in resultats if r.cas.statut != "verifie"]

    score = sum(1 for r in verifies if r.au_centime)
    lignes.append(f"**Score (cas vérifiés) : {score}/{len(verifies)} au centime.**")
    if a_verifier:
        statuts = ", ".join(f"{r.cas.id} ({'OK' if r.au_centime else 'ECART'})" for r in a_verifier)
        lignes.append(f"Cas à confirmer, hors score (voir leur `note`) : {statuts}.")
    lignes.append("")
    lignes.append("| Cas | Statut | Résultat |")
    lignes.append("|---|---|---|")
    for r in resultats:
        etat = "✅ au centime" if r.au_centime else f"❌ {len(r.ecarts)} écart(s)"
        lignes.append(f"| `{r.cas.id}` | {r.cas.statut} | {etat} |")

    echecs = [r for r in resultats if not r.au_centime]
    if echecs:
        lignes.append("")
        lignes.append("## Écarts")
        for r in echecs:
            lignes.append(f"\n### `{r.cas.id}`")
            for ecart in r.ecarts:
                lignes.append(f"- {ecart}")

    return "\n".join(lignes)


def main() -> None:
    referentiel = ReferentielSnapshot()
    resultats = [evaluer_cas(cas, referentiel) for cas in charger_cas()]
    print(generer_rapport(resultats))

    verifies = [r for r in resultats if r.cas.statut == "verifie"]
    if not all(r.au_centime for r in verifies):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
