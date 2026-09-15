"""Schémas de sortie de l'API — reflètent exactement `DroitsHeritier` et `LigneCalcul` (CDC §2.7,
voir `.claude/TODO.md`, L6/6b). Pas de nouveaux modèles de domaine ici : chaque classe ci-dessous
sérialise un type déjà défini dans `domain/`, jamais l'inverse — le domaine reste pur (aucun import
de `pydantic`), c'est cette couche qui traduit.

`Decimal` se sérialise en chaîne JSON par défaut chez pydantic v2 (`Decimal("123.45")` ->
`"123.45"`, vérifié), donc jamais de perte de précision côté client. `Fraction` n'a pas
d'équivalent JSON natif : chaque quote-part est donc rendue comme une chaîne exacte `"num/den"`,
la même convention que `eval/cases/*.json` (`quotes_parts`)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from devolu.domain.resolvers.r1_devolution import Devolution, DevolutionVariante, HeritierDevolution
from devolu.domain.resolvers.r2_liquidation import Liquidation, MasseCivile
from devolu.domain.resolvers.r3_fiscalite import DroitsHeritier, Fiscalite
from devolu.domain.trace import LigneCalcul
from devolu.domain.values import Ref


class LigneCalculOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    libelle: str
    montant: Decimal
    operation: str
    article: str
    article_version: date
    detail: str
    url_source: str | None = None

    @staticmethod
    def depuis(ligne: LigneCalcul) -> LigneCalculOut:
        return LigneCalculOut(
            libelle=ligne.libelle,
            montant=ligne.montant,
            operation=ligne.operation,
            article=ligne.article,
            article_version=ligne.article_version,
            detail=ligne.detail,
            url_source=ligne.url_source,
        )


class HeritierDevolutionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: Ref
    lien_parente: str
    degre: int
    quote_part: str
    fondement_article: str
    demembrement: str
    souche: Ref | None = None
    represente: bool

    @staticmethod
    def depuis(h: HeritierDevolution) -> HeritierDevolutionOut:
        return HeritierDevolutionOut(
            ref=h.ref,
            lien_parente=h.lien_parente,
            degre=h.degre,
            quote_part=f"{h.quote_part.numerator}/{h.quote_part.denominator}",
            fondement_article=h.fondement_article,
            demembrement=h.demembrement,
            souche=h.souche,
            represente=h.represente,
        )


class DevolutionVarianteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    libelle: str
    heritiers: list[HeritierDevolutionOut]
    reserve: str
    quotite_disponible: str

    @staticmethod
    def depuis(v: DevolutionVariante) -> DevolutionVarianteOut:
        return DevolutionVarianteOut(
            libelle=v.libelle,
            heritiers=[HeritierDevolutionOut.depuis(h) for h in v.heritiers],
            reserve=f"{v.reserve.numerator}/{v.reserve.denominator}",
            quotite_disponible=f"{v.quotite_disponible.numerator}/{v.quotite_disponible.denominator}",
        )


class DevolutionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    defunt: Ref
    variantes: list[DevolutionVarianteOut]
    configurations_non_gerees: list[str]

    @staticmethod
    def depuis(d: Devolution) -> DevolutionOut:
        return DevolutionOut(
            defunt=d.defunt,
            variantes=[DevolutionVarianteOut.depuis(v) for v in d.variantes],
            configurations_non_gerees=list(d.configurations_non_gerees),
        )


class MasseCivileOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actif_net: Decimal
    donations_reunies: Decimal
    total: Decimal
    lignes: list[LigneCalculOut]

    @staticmethod
    def depuis(m: MasseCivile) -> MasseCivileOut:
        return MasseCivileOut(
            actif_net=m.actif_net,
            donations_reunies=m.donations_reunies,
            total=m.total,
            lignes=[LigneCalculOut.depuis(ligne) for ligne in m.lignes],
        )


class LiquidationOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    masse_civile: MasseCivileOut
    masse_partageable: Decimal
    parts_brutes: dict[Ref, Decimal]
    lignes: list[LigneCalculOut]

    @staticmethod
    def depuis(liq: Liquidation) -> LiquidationOut:
        return LiquidationOut(
            masse_civile=MasseCivileOut.depuis(liq.masse_civile),
            masse_partageable=liq.masse_partageable,
            parts_brutes=dict(liq.parts_brutes),
            lignes=[LigneCalculOut.depuis(ligne) for ligne in liq.lignes],
        )


class DroitsHeritierOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heritier_ref: Ref
    lien_parente: str
    part_brute: Decimal
    abattement_residuel: Decimal
    part_taxable: Decimal
    droits_dus: Decimal
    lignes: list[LigneCalculOut]

    @staticmethod
    def depuis(dh: DroitsHeritier) -> DroitsHeritierOut:
        return DroitsHeritierOut(
            heritier_ref=dh.heritier_ref,
            lien_parente=dh.lien_parente,
            part_brute=dh.part_brute,
            abattement_residuel=dh.abattement_residuel,
            part_taxable=dh.part_taxable,
            droits_dus=dh.droits_dus,
            lignes=[LigneCalculOut.depuis(ligne) for ligne in dh.lignes],
        )


class FiscaliteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assiette_fiscale: Decimal
    par_heritier: list[DroitsHeritierOut]
    total: Decimal
    lignes: list[LigneCalculOut]

    @staticmethod
    def depuis(f: Fiscalite) -> FiscaliteOut:
        return FiscaliteOut(
            assiette_fiscale=f.assiette_fiscale,
            par_heritier=[DroitsHeritierOut.depuis(dh) for dh in f.par_heritier],
            total=f.total,
            lignes=[LigneCalculOut.depuis(ligne) for ligne in f.lignes],
        )


class MentionsLegales(BaseModel):
    """CDC §1.7 : outil informatif, résultats non opposables — présent dans chaque réponse de
    calcul pour que le front ne puisse pas l'omettre (§6b du plan)."""

    model_config = ConfigDict(extra="forbid")

    texte: str = (
        "Simulation informative, produite par un moteur déterministe sans valeur juridique "
        "opposable. Elle ne remplace pas la consultation d'un notaire ou d'un conseiller en "
        "gestion de patrimoine avant toute décision."
    )


class ReponseCalcul(BaseModel):
    """Enveloppe commune à toute réponse de calcul : `millesime` (NFR Fraîcheur) et
    `mentions_legales` dans chaque réponse, jamais optionnels (§6b du plan)."""

    model_config = ConfigDict(extra="forbid")

    millesime_referentiel: str
    mentions_legales: MentionsLegales = MentionsLegales()


class DevolutionResponse(ReponseCalcul):
    model_config = ConfigDict(extra="forbid")

    devolution: DevolutionOut


class LiquidationResponse(ReponseCalcul):
    model_config = ConfigDict(extra="forbid")

    liquidation: LiquidationOut


class DroitsResponse(ReponseCalcul):
    model_config = ConfigDict(extra="forbid")

    fiscalite: FiscaliteOut


class SimulationResponse(ReponseCalcul):
    """Résultat complet et sourcé d'une simulation (critère de sortie L6, CDC semaine 7) : la
    dévolution civile, sa liquidation et la fiscalité, en une seule réponse sans état.

    `devolution`/`liquidation` sont `null` quand `defunt` n'a aucun descendant vivant ou représenté
    (ordre 1 seul géré, périmètre POC — voir `.claude/TODO.md`, §0 ter) : le cas n'est pas une
    erreur pour autant si la fiscalité reste calculable par ailleurs (legs, assurance-vie — décision
    D6, ces canaux ne dépendent jamais d'une dévolution civile pour exister). Le signal explicite
    de cette dégradation vit dans `avertissement`, jamais silencieux."""

    model_config = ConfigDict(extra="forbid")

    devolution: DevolutionOut | None
    liquidation: LiquidationOut | None
    fiscalite: FiscaliteOut
    avertissement: str | None = None
