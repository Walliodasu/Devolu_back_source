"""Chargement du référentiel YAML vers Neo4j — idempotent (décision D3, ADR-003).

Neo4j est une **projection reconstructible** du YAML, jamais l'inverse (ADR-003) : ce script peut
être rejoué à volonté sans dupliquer quoi que ce soit — chaque `MERGE` porte sur la clé naturelle
d'une *version* (le plus souvent `code` + `valid_from`, une réforme ouvrant toujours une nouvelle
version plutôt que de muter l'ancienne), jamais une clé technique générée à la volée.

Modèle de graphe (voir `adapters/neo4j/snapshot.py`, qui relit exactement ce que ce script écrit) :
- `(:Article {code, corpus, numero, libelle, extrait, url, ancre, valid_from, valid_to,
  recorded_at})` fusionne `articles.yaml` et `citations.yaml` (relation 1:1 par `article_code`
  dans ce référentiel).
- `(:LienParente {code, libelle, degre, ordre})` — pas de bitemporel, une simple taxonomie.
- `(:Abattement|:Exoneration|:RegimeMatrimonial|:RegleArrondi)-[:FONDE_PAR]->(:Article)`.
- `(:Bareme)-[:A_TRANCHE]->(:Tranche {borne_inf, borne_sup, taux, rang})`, chaque tranche recréée
  entièrement à chaque chargement (elle n'a aucune identité propre hors de son barème).
- `(:BaremeUsufruit)-[:A_PALIER]->(:PalierUsufruit {...})`,
  `(:BaremeReserve)-[:A_PALIER]->(:PalierReserve {...})`, même principe.

Tous les montants et taux sont stockés en **chaîne** (`Decimal(str)` exact à la relecture, jamais
un `float` Neo4j) ; toute fraction civile (quote-part, quotité) est stockée comme une paire
`{ *_num, *_den }` d'entiers exacts (décision D4) — jamais un flottant, jamais une chaîne à
reparser au format `"a/b"` qui dupliquerait la logique de `Fraction`.
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml
from neo4j import Driver, GraphDatabase, ManagedTransaction

from devolu.settings import get_settings

_RACINE_REFERENTIEL = Path(__file__).parent.parent / "referentiel"


def _charger_yaml(nom_fichier: str) -> list[dict[str, Any]]:
    chemin = _RACINE_REFERENTIEL / nom_fichier
    with chemin.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def _iso_datetime(valeur: datetime | date) -> str:
    if isinstance(valeur, datetime):
        return valeur.isoformat()
    return datetime.combine(valeur, datetime.min.time()).isoformat()


def _creer_contraintes(tx: ManagedTransaction) -> None:
    # `IF NOT EXISTS` rend la création des contraintes elle-même idempotente — nécessaire pour que
    # ce script puisse tourner en CI à chaque déploiement sans jamais échouer sur un rejeu.
    contraintes = [
        "CREATE CONSTRAINT article_code IF NOT EXISTS FOR (a:Article) REQUIRE a.code IS UNIQUE",
        "CREATE CONSTRAINT lien_parente_code IF NOT EXISTS "
        "FOR (l:LienParente) REQUIRE l.code IS UNIQUE",
    ]
    for cypher in contraintes:
        tx.run(cypher)


def _charger_articles(tx: ManagedTransaction) -> None:
    articles = _charger_yaml("articles.yaml")
    citations = {c["article_code"]: c for c in _charger_yaml("citations.yaml")}
    for a in articles:
        citation = citations.get(a["code"], {})
        tx.run(
            """
            MERGE (n:Article {code: $code})
            SET n.corpus = $corpus,
                n.numero = $numero,
                n.libelle = $libelle,
                n.extrait = $extrait,
                n.url = $url,
                n.ancre = $ancre,
                n.valid_from = date($valid_from),
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            """,
            code=a["code"],
            corpus=a["corpus"],
            numero=str(a["numero"]),
            libelle=a["libelle"],
            extrait=citation.get("extrait", "").strip(),
            url=citation.get("url", a.get("url_legifrance", "")),
            ancre=citation.get("ancre", ""),
            valid_from=a["valid_from"].isoformat(),
            valid_to=a["valid_to"].isoformat() if a.get("valid_to") else None,
            recorded_at=_iso_datetime(a["recorded_at"]),
        )


def _charger_liens_parente(tx: ManagedTransaction) -> None:
    for lien in _charger_yaml("liens_parente.yaml"):
        tx.run(
            """
            MERGE (n:LienParente {code: $code})
            SET n.libelle = $libelle, n.degre = $degre, n.ordre = $ordre
            """,
            code=lien["code"],
            libelle=lien["libelle"],
            degre=lien["degre"],
            ordre=lien["ordre"],
        )


def _lier_article(tx: ManagedTransaction, label: str, code: str, article_code: str | None) -> None:
    if article_code is None:
        return
    # `label` vient toujours d'une constante littérale interne à ce module (jamais d'une entrée
    # utilisateur) — l'interpolation ne construit pas de Cypher à partir d'une donnée du YAML.
    tx.run(
        f"""
        MATCH (n:{label} {{code: $code}})
        MATCH (art:Article {{code: $article_code}})
        MERGE (n)-[:FONDE_PAR]->(art)
        """,
        code=code,
        article_code=article_code,
    )


def _charger_abattements(tx: ManagedTransaction) -> None:
    for a in _charger_yaml("abattements.yaml"):
        tx.run(
            """
            MERGE (n:Abattement {code: $code, valid_from: date($valid_from)})
            SET n.libelle = $libelle,
                n.lien_parente = $lien_parente,
                n.montant = $montant,
                n.portee = $portee,
                n.renouvelable_ans = $renouvelable_ans,
                n.cumulable_avec = $cumulable_avec,
                n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            """,
            code=a["code"],
            libelle=a["libelle"],
            lien_parente=a["lien_parente"],
            montant=str(a["montant"]),
            portee=a["portee"],
            renouvelable_ans=a["renouvelable_ans"],
            cumulable_avec=list(a["cumulable_avec"]),
            article_code=a["article_code"],
            valid_from=a["valid_from"].isoformat(),
            valid_to=a["valid_to"].isoformat() if a.get("valid_to") else None,
            recorded_at=_iso_datetime(a["recorded_at"]),
        )
        _lier_article(tx, "Abattement", a["code"], a["article_code"])


def _charger_exonerations(tx: ManagedTransaction) -> None:
    for e in _charger_yaml("exonerations.yaml"):
        tx.run(
            """
            MERGE (n:Exoneration {code: $code, valid_from: date($valid_from)})
            SET n.libelle = $libelle,
                n.lien_parente = $lien_parente,
                n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            """,
            code=e["code"],
            libelle=e["libelle"],
            lien_parente=e["lien_parente"],
            article_code=e["article_code"],
            valid_from=e["valid_from"].isoformat(),
            valid_to=e["valid_to"].isoformat() if e.get("valid_to") else None,
            recorded_at=_iso_datetime(e["recorded_at"]),
        )
        _lier_article(tx, "Exoneration", e["code"], e["article_code"])


def _charger_regimes(tx: ManagedTransaction) -> None:
    for r in _charger_yaml("regimes_matrimoniaux.yaml"):
        tx.run(
            """
            MERGE (n:RegimeMatrimonial {code: $code, valid_from: date($valid_from)})
            SET n.libelle = $libelle,
                n.quote_part_commune_num = $num,
                n.quote_part_commune_den = $den,
                n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            """,
            code=r["code"],
            libelle=r["libelle"],
            num=r["quote_part_commune_num"],
            den=r["quote_part_commune_den"],
            article_code=r["article_code"],
            valid_from=r["valid_from"].isoformat(),
            valid_to=r["valid_to"].isoformat() if r.get("valid_to") else None,
            recorded_at=_iso_datetime(r["recorded_at"]),
        )
        _lier_article(tx, "RegimeMatrimonial", r["code"], r["article_code"])


def _charger_arrondis(tx: ManagedTransaction) -> None:
    for a in _charger_yaml("arrondis.yaml"):
        tx.run(
            """
            MERGE (n:RegleArrondi {portee: $portee, valid_from: date($valid_from)})
            SET n.unite = $unite,
                n.mode = $mode,
                n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            """,
            portee=a["portee"],
            unite=str(a["unite"]),
            mode=a["mode"],
            article_code=a.get("article_code"),
            valid_from=a["valid_from"].isoformat(),
            valid_to=a["valid_to"].isoformat() if a.get("valid_to") else None,
            recorded_at=_iso_datetime(a["recorded_at"]),
        )
        if a.get("article_code"):
            tx.run(
                """
                MATCH (n:RegleArrondi {portee: $portee, valid_from: date($valid_from)})
                MATCH (art:Article {code: $article_code})
                MERGE (n)-[:FONDE_PAR]->(art)
                """,
                portee=a["portee"],
                valid_from=a["valid_from"].isoformat(),
                article_code=a["article_code"],
            )


def _charger_baremes(tx: ManagedTransaction) -> None:
    for b in _charger_yaml("baremes.yaml"):
        tx.run(
            """
            MERGE (n:Bareme {code: $code, valid_from: date($valid_from)})
            SET n.lien_parente = $lien_parente,
                n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            WITH n
            OPTIONAL MATCH (n)-[r:A_TRANCHE]->(t:Tranche)
            DELETE r, t
            """,
            code=b["code"],
            lien_parente=b["lien_parente"],
            article_code=b["article_code"],
            valid_from=b["valid_from"].isoformat(),
            valid_to=b["valid_to"].isoformat() if b.get("valid_to") else None,
            recorded_at=_iso_datetime(b["recorded_at"]),
        )
        for t in b["tranches"]:
            tx.run(
                """
                MATCH (n:Bareme {code: $code, valid_from: date($valid_from)})
                CREATE (n)-[:A_TRANCHE]->(:Tranche {
                    borne_inf: $borne_inf, borne_sup: $borne_sup, taux: $taux, rang: $rang
                })
                """,
                code=b["code"],
                valid_from=b["valid_from"].isoformat(),
                borne_inf=str(t["borne_inf"]),
                borne_sup=str(t["borne_sup"]) if t["borne_sup"] is not None else None,
                taux=str(t["taux"]),
                rang=t["rang"],
            )
        _lier_article(tx, "Bareme", b["code"], b["article_code"])


def _charger_bareme_usufruit(tx: ManagedTransaction) -> None:
    for b in _charger_yaml("bareme_usufruit.yaml"):
        tx.run(
            """
            MERGE (n:BaremeUsufruit {code: $code, valid_from: date($valid_from)})
            SET n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            WITH n
            OPTIONAL MATCH (n)-[r:A_PALIER]->(p:PalierUsufruit)
            DELETE r, p
            """,
            code=b["code"],
            article_code=b["article_code"],
            valid_from=b["valid_from"].isoformat(),
            valid_to=b["valid_to"].isoformat() if b.get("valid_to") else None,
            recorded_at=_iso_datetime(b["recorded_at"]),
        )
        for p in b["paliers"]:
            tx.run(
                """
                MATCH (n:BaremeUsufruit {code: $code, valid_from: date($valid_from)})
                CREATE (n)-[:A_PALIER]->(:PalierUsufruit {
                    age_max_exclu: $age_max_exclu, usufruit_num: $num, usufruit_den: $den
                })
                """,
                code=b["code"],
                valid_from=b["valid_from"].isoformat(),
                age_max_exclu=p["age_max_exclu"],
                num=p["usufruit_num"],
                den=p["usufruit_den"],
            )
        _lier_article(tx, "BaremeUsufruit", b["code"], b["article_code"])


def _charger_bareme_reserve(tx: ManagedTransaction) -> None:
    for b in _charger_yaml("bareme_reserve.yaml"):
        tx.run(
            """
            MERGE (n:BaremeReserve {code: $code, valid_from: date($valid_from)})
            SET n.article_code = $article_code,
                n.valid_to = CASE WHEN $valid_to IS NULL THEN NULL ELSE date($valid_to) END,
                n.recorded_at = localdatetime($recorded_at)
            WITH n
            OPTIONAL MATCH (n)-[r:A_PALIER]->(p:PalierReserve)
            DELETE r, p
            """,
            code=b["code"],
            article_code=b["article_code"],
            valid_from=b["valid_from"].isoformat(),
            valid_to=b["valid_to"].isoformat() if b.get("valid_to") else None,
            recorded_at=_iso_datetime(b["recorded_at"]),
        )
        for p in b["paliers"]:
            tx.run(
                """
                MATCH (n:BaremeReserve {code: $code, valid_from: date($valid_from)})
                CREATE (n)-[:A_PALIER]->(:PalierReserve {
                    nb_enfants_min: $nb_enfants_min, reserve_num: $num, reserve_den: $den
                })
                """,
                code=b["code"],
                valid_from=b["valid_from"].isoformat(),
                nb_enfants_min=p["nb_enfants_min"],
                num=p["reserve_num"],
                den=p["reserve_den"],
            )
        _lier_article(tx, "BaremeReserve", b["code"], b["article_code"])


def charger(driver: Driver) -> None:
    with driver.session() as session:
        session.execute_write(_creer_contraintes)
        session.execute_write(_charger_articles)
        session.execute_write(_charger_liens_parente)
        session.execute_write(_charger_abattements)
        session.execute_write(_charger_exonerations)
        session.execute_write(_charger_regimes)
        session.execute_write(_charger_arrondis)
        session.execute_write(_charger_baremes)
        session.execute_write(_charger_bareme_usufruit)
        session.execute_write(_charger_bareme_reserve)


def main() -> None:
    settings = get_settings()
    if not settings.neo4j_uri or not settings.neo4j_user or not settings.neo4j_password:
        print(
            "poe load-referentiel : DEVOLU_NEO4J_URI/NEO4J_USER/NEO4J_PASSWORD requis.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
    )
    try:
        driver.verify_connectivity()
        charger(driver)
    finally:
        driver.close()
    print("poe load-referentiel : référentiel chargé dans Neo4j.", file=sys.stderr)


if __name__ == "__main__":
    main()
