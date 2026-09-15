"""Snapshot en mémoire du référentiel — implémentation de référence du port `ReferentielReader`
(décision D2, ADR-002).

Charge `referentiel/*.yaml` (décision D3, ADR-003) une fois, au démarrage, puis reste immuable :
aucune donnée de cas n'y transite jamais, seul le référentiel public et partagé. C'est cette
implémentation qui sert de la phase P4 à P6 pour le développement du domaine ; l'adaptateur Neo4j
(phase P5) implémente le même port et se valide contre la même suite de tests de contrat.

Discipline de conversion numérique, partout dans ce module : un montant vient toujours d'un
littéral YAML **entier nu** (`Decimal(int)` est exact) et une fraction ou un taux vient toujours
d'un littéral **entre guillemets** dans le YAML (`Decimal(str)`/`Fraction(int, int)` sont exacts) —
jamais un `float` PyYAML ne doit atteindre un type du domaine. `tests/security/test_pas_de_float.py`
ne scanne que `domain/`, pas `adapters/` : c'est ici, et seulement ici, que la vigilance doit être
manuelle plutôt qu'automatisée par ce test précis.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import yaml

from devolu.domain.errors import ReferentielIncomplet
from devolu.domain.referentiel.bitemporel_select import visible
from devolu.domain.referentiel.models import (
    Abattement,
    ArticleLoi,
    Bareme,
    BaremeReserve,
    BaremeUsufruit,
    Citation,
    Condition,
    Exoneration,
    LienParente,
    PalierReserve,
    PalierUsufruit,
    RegimeMatrimonial,
    RegleArrondi,
    TrancheBareme,
)
from devolu.domain.values import Bitemporel

_RACINE_PAR_DEFAUT = Path("referentiel")


def _bitemporel(entree: dict[str, Any]) -> Bitemporel:
    recorded_at = entree["recorded_at"]
    if isinstance(recorded_at, date) and not isinstance(recorded_at, datetime):
        # Garde-fou : un `recorded_at` écrit sans heure dans le YAML resterait une `date`, pas un
        # `datetime`, ce que `Bitemporel` exige.
        recorded_at = datetime.combine(recorded_at, datetime.min.time())
    return Bitemporel(
        valid_from=entree["valid_from"], valid_to=entree.get("valid_to"), recorded_at=recorded_at
    )


def _charger_yaml(chemin: Path) -> Any:
    with chemin.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


class ReferentielSnapshot:
    """Implémentation de référence de `ReferentielReader`. Immuable après construction."""

    def __init__(self, racine: Path | None = None) -> None:
        racine = racine or _RACINE_PAR_DEFAUT

        self._articles: dict[str, ArticleLoi] = self._charger_articles(racine / "articles.yaml")
        self._citations: dict[str, Citation] = self._charger_citations(racine / "citations.yaml")
        self._liens_parente: dict[str, LienParente] = self._charger_liens_parente(
            racine / "liens_parente.yaml"
        )
        self._abattements: dict[str, list[Abattement]] = self._charger_abattements(
            racine / "abattements.yaml"
        )
        self._exonerations: dict[str, list[Exoneration]] = self._charger_exonerations(
            racine / "exonerations.yaml"
        )
        self._baremes: dict[str, list[Bareme]] = self._charger_baremes(racine / "baremes.yaml")
        self._baremes_usufruit: list[BaremeUsufruit] = self._charger_baremes_usufruit(
            racine / "bareme_usufruit.yaml"
        )
        self._baremes_reserve: list[BaremeReserve] = self._charger_baremes_reserve(
            racine / "bareme_reserve.yaml"
        )
        self._regimes: dict[str, list[RegimeMatrimonial]] = self._charger_regimes(
            racine / "regimes_matrimoniaux.yaml"
        )
        self._arrondis: dict[str, list[RegleArrondi]] = self._charger_arrondis(
            racine / "arrondis.yaml"
        )
        # Aucune Condition n'est chargée au millésime 2026-09-15 (voir ADR-015) : le fichier
        # `conditions.yaml` n'existe pas encore, et c'est délibéré, pas un oubli.
        self._conditions: dict[str, list[Condition]] = {}

        self._millesime = self._calculer_millesime()

    # -- chargement -----------------------------------------------------------------------

    @staticmethod
    def _charger_articles(chemin: Path) -> dict[str, ArticleLoi]:
        brut = _charger_yaml(chemin)
        return {
            e["code"]: ArticleLoi(
                code=e["code"],
                corpus=e["corpus"],
                numero=e["numero"],
                libelle=e["libelle"],
                bitemporel=_bitemporel(e),
            )
            for e in brut
        }

    @staticmethod
    def _charger_citations(chemin: Path) -> dict[str, Citation]:
        brut = _charger_yaml(chemin)
        return {
            e["article_code"]: Citation(
                article_code=e["article_code"],
                extrait=e["extrait"].strip(),
                ancre=e["ancre"],
                url=e["url"],
            )
            for e in brut
        }

    @staticmethod
    def _charger_liens_parente(chemin: Path) -> dict[str, LienParente]:
        brut = _charger_yaml(chemin)
        return {
            e["code"]: LienParente(
                code=e["code"], libelle=e["libelle"], degre=e["degre"], ordre=e["ordre"]
            )
            for e in brut
        }

    @staticmethod
    def _charger_abattements(chemin: Path) -> dict[str, list[Abattement]]:
        brut = _charger_yaml(chemin)
        par_lien: dict[str, list[Abattement]] = {}
        for e in brut:
            abattement = Abattement(
                code=e["code"],
                libelle=e["libelle"],
                lien_parente=e["lien_parente"],
                montant=Decimal(e["montant"]),
                portee=e["portee"],
                renouvelable_ans=e["renouvelable_ans"],
                cumulable_avec=tuple(e["cumulable_avec"]),
                article_code=e["article_code"],
                bitemporel=_bitemporel(e),
            )
            par_lien.setdefault(e["lien_parente"], []).append(abattement)
        return par_lien

    @staticmethod
    def _charger_exonerations(chemin: Path) -> dict[str, list[Exoneration]]:
        brut = _charger_yaml(chemin)
        par_lien: dict[str, list[Exoneration]] = {}
        for e in brut:
            exoneration = Exoneration(
                code=e["code"],
                libelle=e["libelle"],
                lien_parente=e["lien_parente"],
                article_code=e["article_code"],
                bitemporel=_bitemporel(e),
            )
            par_lien.setdefault(e["lien_parente"], []).append(exoneration)
        return par_lien

    @staticmethod
    def _charger_baremes(chemin: Path) -> dict[str, list[Bareme]]:
        brut = _charger_yaml(chemin)
        par_lien: dict[str, list[Bareme]] = {}
        for e in brut:
            tranches = tuple(
                TrancheBareme(
                    borne_inf=Decimal(t["borne_inf"]),
                    borne_sup=None if t["borne_sup"] is None else Decimal(t["borne_sup"]),
                    taux=Decimal(t["taux"]),
                    rang=t["rang"],
                )
                for t in e["tranches"]
            )
            bareme = Bareme(
                code=e["code"],
                lien_parente=e["lien_parente"],
                tranches=tranches,
                article_code=e["article_code"],
                bitemporel=_bitemporel(e),
            )
            par_lien.setdefault(e["lien_parente"], []).append(bareme)
        return par_lien

    @staticmethod
    def _charger_baremes_usufruit(chemin: Path) -> list[BaremeUsufruit]:
        brut = _charger_yaml(chemin)
        resultat = []
        for e in brut:
            paliers = tuple(
                PalierUsufruit(
                    age_max_exclu=p["age_max_exclu"],
                    pct_usufruit=Fraction(p["usufruit_num"], p["usufruit_den"]),
                )
                for p in e["paliers"]
            )
            resultat.append(
                BaremeUsufruit(
                    code=e["code"],
                    paliers=paliers,
                    article_code=e["article_code"],
                    bitemporel=_bitemporel(e),
                )
            )
        return resultat

    @staticmethod
    def _charger_baremes_reserve(chemin: Path) -> list[BaremeReserve]:
        brut = _charger_yaml(chemin)
        resultat = []
        for e in brut:
            paliers = tuple(
                PalierReserve(
                    nb_enfants_min=p["nb_enfants_min"],
                    quotite_reserve=Fraction(p["reserve_num"], p["reserve_den"]),
                )
                for p in e["paliers"]
            )
            resultat.append(
                BaremeReserve(
                    code=e["code"],
                    paliers=paliers,
                    article_code=e["article_code"],
                    bitemporel=_bitemporel(e),
                )
            )
        return resultat

    @staticmethod
    def _charger_regimes(chemin: Path) -> dict[str, list[RegimeMatrimonial]]:
        brut = _charger_yaml(chemin)
        par_code: dict[str, list[RegimeMatrimonial]] = {}
        for e in brut:
            regime = RegimeMatrimonial(
                code=e["code"],
                libelle=e["libelle"],
                quote_part_commune=Fraction(
                    e["quote_part_commune_num"], e["quote_part_commune_den"]
                ),
                article_code=e["article_code"],
                bitemporel=_bitemporel(e),
            )
            par_code.setdefault(e["code"], []).append(regime)
        return par_code

    @staticmethod
    def _charger_arrondis(chemin: Path) -> dict[str, list[RegleArrondi]]:
        brut = _charger_yaml(chemin)
        par_portee: dict[str, list[RegleArrondi]] = {}
        for e in brut:
            regle = RegleArrondi(
                portee=e["portee"],
                unite=Decimal(e["unite"]),
                mode=e["mode"],
                article_code=e["article_code"],
                bitemporel=_bitemporel(e),
            )
            par_portee.setdefault(e["portee"], []).append(regle)
        return par_portee

    def _calculer_millesime(self) -> str:
        toutes_dates_connaissance = [a.bitemporel.recorded_at for a in self._articles.values()]
        if not toutes_dates_connaissance:
            raise ValueError("référentiel vide : aucun article chargé")
        return max(toutes_dates_connaissance).date().isoformat()

    # -- ReferentielReader ------------------------------------------------------------------

    def abattement(self, lien_parente: str, as_of: date) -> Abattement | None:
        return visible(self._abattements.get(lien_parente, []), as_of)

    def bareme(self, lien_parente: str, as_of: date) -> Bareme:
        resultat = visible(self._baremes.get(lien_parente, []), as_of)
        if resultat is None:
            raise ReferentielIncomplet(f"aucun barème pour {lien_parente!r} visible au {as_of}")
        return resultat

    def bareme_usufruit(self, as_of: date) -> BaremeUsufruit:
        resultat = visible(self._baremes_usufruit, as_of)
        if resultat is None:
            raise ReferentielIncomplet(f"aucun barème d'usufruit visible au {as_of}")
        return resultat

    def quotite_usufruit(self, age_usufruitier: int, as_of: date) -> Fraction:
        bareme = self.bareme_usufruit(as_of)
        for palier in bareme.paliers:
            if palier.age_max_exclu is None or age_usufruitier < palier.age_max_exclu:
                return palier.pct_usufruit
        raise AssertionError("barème d'usufruit mal formé : aucun palier ouvert en dernier")

    def bareme_reserve(self, as_of: date) -> BaremeReserve:
        resultat = visible(self._baremes_reserve, as_of)
        if resultat is None:
            raise ReferentielIncomplet(f"aucun barème de réserve visible au {as_of}")
        return resultat

    def reserve(self, nb_enfants: int, as_of: date) -> Fraction:
        if nb_enfants < 1:
            raise ValueError("la réserve héréditaire des descendants suppose au moins un enfant")
        bareme_actif = self.bareme_reserve(as_of)

        resultat: Fraction | None = None
        for palier in sorted(bareme_actif.paliers, key=lambda p: p.nb_enfants_min):
            if nb_enfants >= palier.nb_enfants_min:
                resultat = palier.quotite_reserve
        if resultat is None:
            raise AssertionError("barème de réserve mal formé : aucun palier applicable")
        return resultat

    def regime(self, code: str, as_of: date) -> RegimeMatrimonial:
        resultat = visible(self._regimes.get(code, []), as_of)
        if resultat is None:
            raise ReferentielIncomplet(
                f"régime matrimonial {code!r} introuvable ou non visible au {as_of}"
            )
        return resultat

    def exoneration(self, lien_parente: str, as_of: date) -> Exoneration | None:
        return visible(self._exonerations.get(lien_parente, []), as_of)

    def conditions(self, code: str, as_of: date) -> list[Condition]:
        return list(self._conditions.get(code, []))

    def regle_arrondi(self, portee: str, as_of: date) -> RegleArrondi:
        resultat = visible(self._arrondis.get(portee, []), as_of)
        if resultat is None:
            raise ReferentielIncomplet(
                f"règle d'arrondi {portee!r} introuvable ou non visible au {as_of}"
            )
        return resultat

    def citations(self, article_codes: Sequence[str]) -> list[Citation]:
        return [self._citations[code] for code in article_codes if code in self._citations]

    def millesime(self) -> str:
        return self._millesime
