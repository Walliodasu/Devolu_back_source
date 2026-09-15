"""Seconde implémentation de `ReferentielReader`, adossée à Neo4j (décision Q4, phase P5).

Relit exactement le graphe écrit par `scripts/load_referentiel.py` (voir sa docstring pour le
modèle complet). Chaque méthode récupère **toutes** les versions candidates d'une règle puis
délègue la sélection bitemporelle à `domain.referentiel.bitemporel_select.visible` — la même
fonction pure que `adapters.memory.ReferentielSnapshot` utilise : les deux adaptateurs partagent
donc la même sémantique de sélection par construction, jamais deux implémentations qui pourraient
diverger. C'est précisément ce que `tests/contract/test_ports_equivalents.py` vérifie.

Neo4j reste hors du chemin de calcul chaud (décision D2) : chaque résolveur continue d'interroger
`adapters.memory.ReferentielSnapshot` (chargé une fois en mémoire) ; cet adaptateur sert
l'exploration du référentiel lui-même (routes publiques, sous-graphe de preuve, phase P5+),
jamais une requête de simulation.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction
from typing import Any

from neo4j import Driver

from devolu.domain.errors import ReferentielIncomplet
from devolu.domain.referentiel.bitemporel_select import visible
from devolu.domain.referentiel.models import (
    Abattement,
    Bareme,
    BaremeReserve,
    BaremeUsufruit,
    Citation,
    Condition,
    Exoneration,
    PalierReserve,
    PalierUsufruit,
    RegimeMatrimonial,
    RegleArrondi,
    TrancheBareme,
)
from devolu.domain.values import Bitemporel


def _bitemporel(record: dict[str, Any]) -> Bitemporel:
    valid_to = record.get("valid_to")
    return Bitemporel(
        valid_from=record["valid_from"].to_native(),
        valid_to=valid_to.to_native() if valid_to is not None else None,
        recorded_at=record["recorded_at"].to_native(),
    )


class Neo4jReferentielSnapshot:
    """Implémentation de `ReferentielReader` adossée à Neo4j. `close()` doit être appelé à
    l'arrêt du processus (voir `api.deps`, qui en garde une seule instance pour toute sa durée)."""

    def __init__(self, driver: Driver) -> None:
        self._driver = driver

    def close(self) -> None:
        self._driver.close()

    # -- ReferentielReader ------------------------------------------------------------------

    def abattement(self, lien_parente: str, as_of: date) -> Abattement | None:
        with self._driver.session() as session:
            lignes = session.run(
                "MATCH (n:Abattement {lien_parente: $lien}) RETURN n", lien=lien_parente
            ).data()
        candidats = [
            Abattement(
                code=r["n"]["code"],
                libelle=r["n"]["libelle"],
                lien_parente=r["n"]["lien_parente"],
                montant=Decimal(r["n"]["montant"]),
                portee=r["n"]["portee"],
                renouvelable_ans=r["n"].get("renouvelable_ans"),
                cumulable_avec=tuple(r["n"]["cumulable_avec"]),
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        return visible(candidats, as_of)

    def bareme(self, lien_parente: str, as_of: date) -> Bareme:
        with self._driver.session() as session:
            lignes = session.run(
                """
                MATCH (n:Bareme {lien_parente: $lien})
                OPTIONAL MATCH (n)-[:A_TRANCHE]->(t:Tranche)
                RETURN n, collect(t) AS tranches
                """,
                lien=lien_parente,
            ).data()
        candidats = [
            Bareme(
                code=r["n"]["code"],
                lien_parente=r["n"]["lien_parente"],
                tranches=tuple(
                    TrancheBareme(
                        borne_inf=Decimal(t["borne_inf"]),
                        borne_sup=Decimal(t["borne_sup"])
                        if t.get("borne_sup") is not None
                        else None,
                        taux=Decimal(t["taux"]),
                        rang=t["rang"],
                    )
                    for t in sorted(r["tranches"], key=lambda t: t["rang"])
                ),
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        resultat = visible(candidats, as_of)
        if resultat is None:
            raise ReferentielIncomplet(f"aucun barème pour {lien_parente!r} visible au {as_of}")
        return resultat

    def bareme_usufruit(self, as_of: date) -> BaremeUsufruit:
        with self._driver.session() as session:
            lignes = session.run(
                """
                MATCH (n:BaremeUsufruit)
                OPTIONAL MATCH (n)-[:A_PALIER]->(p:PalierUsufruit)
                RETURN n, collect(p) AS paliers
                """
            ).data()
        candidats = [
            BaremeUsufruit(
                code=r["n"]["code"],
                paliers=tuple(
                    PalierUsufruit(
                        age_max_exclu=p.get("age_max_exclu"),
                        pct_usufruit=Fraction(p["usufruit_num"], p["usufruit_den"]),
                    )
                    for p in sorted(
                        r["paliers"],
                        key=lambda p: (
                            p.get("age_max_exclu") is None,
                            p.get("age_max_exclu") or 0,
                        ),
                    )
                ),
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        resultat = visible(candidats, as_of)
        if resultat is None:
            raise ReferentielIncomplet(f"aucun barème d'usufruit visible au {as_of}")
        return resultat

    def quotite_usufruit(self, age_usufruitier: int, as_of: date) -> Fraction:
        bareme = self.bareme_usufruit(as_of)
        for palier in bareme.paliers:
            if palier.age_max_exclu is None or age_usufruitier < palier.age_max_exclu:
                return palier.pct_usufruit
        raise AssertionError("barème d'usufruit mal formé : aucun palier applicable")

    def bareme_reserve(self, as_of: date) -> BaremeReserve:
        with self._driver.session() as session:
            lignes = session.run(
                """
                MATCH (n:BaremeReserve)
                OPTIONAL MATCH (n)-[:A_PALIER]->(p:PalierReserve)
                RETURN n, collect(p) AS paliers
                """
            ).data()
        candidats = [
            BaremeReserve(
                code=r["n"]["code"],
                paliers=tuple(
                    PalierReserve(
                        nb_enfants_min=p["nb_enfants_min"],
                        quotite_reserve=Fraction(p["reserve_num"], p["reserve_den"]),
                    )
                    for p in sorted(r["paliers"], key=lambda p: p["nb_enfants_min"])
                ),
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        resultat = visible(candidats, as_of)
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
        with self._driver.session() as session:
            lignes = session.run(
                "MATCH (n:RegimeMatrimonial {code: $code}) RETURN n", code=code
            ).data()
        candidats = [
            RegimeMatrimonial(
                code=r["n"]["code"],
                libelle=r["n"]["libelle"],
                quote_part_commune=Fraction(
                    r["n"]["quote_part_commune_num"], r["n"]["quote_part_commune_den"]
                ),
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        resultat = visible(candidats, as_of)
        if resultat is None:
            raise ReferentielIncomplet(
                f"régime matrimonial {code!r} introuvable ou non visible au {as_of}"
            )
        return resultat

    def exoneration(self, lien_parente: str, as_of: date) -> Exoneration | None:
        with self._driver.session() as session:
            lignes = session.run(
                "MATCH (n:Exoneration {lien_parente: $lien}) RETURN n", lien=lien_parente
            ).data()
        candidats = [
            Exoneration(
                code=r["n"]["code"],
                libelle=r["n"]["libelle"],
                lien_parente=r["n"]["lien_parente"],
                article_code=r["n"]["article_code"],
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        return visible(candidats, as_of)

    def conditions(self, code: str, as_of: date) -> list[Condition]:
        # Aucune `Condition` n'est chargée au millésime 2026-09-15 (voir ADR-015) :
        # `conditions.yaml` n'existe pas encore côté YAML, donc rien à charger côté Neo4j non
        # plus — même choix que `adapters.memory.ReferentielSnapshot`.
        return []

    def regle_arrondi(self, portee: str, as_of: date) -> RegleArrondi:
        with self._driver.session() as session:
            lignes = session.run(
                "MATCH (n:RegleArrondi {portee: $portee}) RETURN n", portee=portee
            ).data()
        candidats = [
            RegleArrondi(
                portee=r["n"]["portee"],
                unite=Decimal(r["n"]["unite"]),
                mode=r["n"]["mode"],
                article_code=r["n"].get("article_code"),
                bitemporel=_bitemporel(r["n"]),
            )
            for r in lignes
        ]
        resultat = visible(candidats, as_of)
        if resultat is None:
            raise ReferentielIncomplet(
                f"règle d'arrondi {portee!r} introuvable ou non visible au {as_of}"
            )
        return resultat

    def citations(self, article_codes: Sequence[str]) -> list[Citation]:
        with self._driver.session() as session:
            lignes = session.run(
                "MATCH (n:Article) WHERE n.code IN $codes RETURN n",
                codes=list(article_codes),
            ).data()
        par_code = {
            r["n"]["code"]: Citation(
                article_code=r["n"]["code"],
                extrait=r["n"]["extrait"],
                ancre=r["n"]["ancre"],
                url=r["n"]["url"],
            )
            for r in lignes
        }
        # Préserve l'ordre demandé, comme `adapters.memory.ReferentielSnapshot.citations`.
        return [par_code[code] for code in article_codes if code in par_code]

    def millesime(self) -> str:
        with self._driver.session() as session:
            resultat = session.run("MATCH (n:Article) RETURN max(n.recorded_at) AS m").single()
        if resultat is None or resultat["m"] is None:
            raise ReferentielIncomplet("référentiel Neo4j vide : aucun article chargé")
        valeur: datetime = resultat["m"].to_native()
        return valeur.date().isoformat()
