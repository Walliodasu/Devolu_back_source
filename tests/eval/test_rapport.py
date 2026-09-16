"""`eval.rapport.generer_rapport` produit le tableau comparatif à quatre colonnes — « le livrable
le plus important du projet pour un recruteur » (CDC §2.9). Deux invariants sont non négociables et
testés ici avec des objets minimaux (pas de vrai appel LLM, pas de vrai calcul Dévolu) :

- une case du relevé manuel (`eval/simulateurs_manuels.json`) qui vaut encore `null` doit s'afficher
  « à renseigner » — jamais une valeur vide qui se confondrait avec un relevé fait à zéro euro, et
  jamais une valeur inventée (même NFR « aveu d'ignorance » que `ConfigurationNonGeree` côté
  moteur, appliquée ici à l'outillage d'évaluation) ;
- un cas absent du fichier de relevé (pas encore dans `simulateurs_manuels.json` du tout) doit être
  distingué (« — ») d'un cas présent mais non renseigné (« à renseigner »).
"""

from __future__ import annotations

from decimal import Decimal

from eval.baselines.mesure import ResultatBaseline
from eval.harness import ResultatCas, charger_cas
from eval.rapport import generer_rapport
from eval.schema import CasEval


def _cas(id_cas: str) -> CasEval:
    for cas in charger_cas():
        if cas.id == id_cas:
            return cas
    raise AssertionError(f"cas {id_cas!r} introuvable")


def _resultat_baseline(cas: CasEval, montant_obtenu: Decimal | None) -> ResultatBaseline:
    return ResultatBaseline(
        cas=cas,
        reponse_brute=str(montant_obtenu) if montant_obtenu is not None else "",
        montant_obtenu=montant_obtenu,
        montant_attendu=cas.attendu.total_droits,
    )


def _ligne_du_cas(rapport: str, id_cas: str) -> str:
    return next(ligne for ligne in rapport.splitlines() if f"`{id_cas}`" in ligne)


def test_generer_rapport_case_null_du_releve_manuel_affiche_a_renseigner() -> None:
    cas = _cas("01-socle")
    resultats_devolu = {cas.id: ResultatCas(cas=cas, ecarts=())}
    resultats_llm = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    resultats_rag = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    releves_manuels = {
        cas.id: {"simulateur_a": None, "url_a": None, "simulateur_b": None, "url_b": None}
    }

    rapport = generer_rapport(resultats_devolu, resultats_llm, resultats_rag, releves_manuels)

    ligne = _ligne_du_cas(rapport, cas.id)
    assert "à renseigner" in ligne
    # Jamais une valeur inventée à la place.
    assert "None" not in ligne


def test_generer_rapport_cas_absent_du_releve_manuel_affiche_un_tiret() -> None:
    cas = _cas("04-representation-deux-niveaux")
    resultats_devolu = {cas.id: ResultatCas(cas=cas, ecarts=())}
    resultats_llm = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    resultats_rag = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    releves_manuels: dict[str, dict[str, str | None]] = {}  # aucun relevé pour ce cas

    rapport = generer_rapport(resultats_devolu, resultats_llm, resultats_rag, releves_manuels)

    ligne = _ligne_du_cas(rapport, cas.id)
    assert ligne.rstrip("|").rstrip().endswith("—")


def test_generer_rapport_case_renseignee_affiche_les_deux_montants() -> None:
    cas = _cas("01-socle")
    resultats_devolu = {cas.id: ResultatCas(cas=cas, ecarts=())}
    resultats_llm = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    resultats_rag = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    releves_manuels = {
        cas.id: {
            "simulateur_a": "31388",
            "url_a": "https://a",
            "simulateur_b": "31400",
            "url_b": "https://b",
        }
    }

    rapport = generer_rapport(resultats_devolu, resultats_llm, resultats_rag, releves_manuels)

    ligne = _ligne_du_cas(rapport, cas.id)
    assert "31388 €" in ligne
    assert "31400 €" in ligne


def test_generer_rapport_marque_un_echec_de_baseline_avec_le_montant_obtenu() -> None:
    cas = _cas("01-socle")
    resultats_devolu = {cas.id: ResultatCas(cas=cas, ecarts=())}
    resultats_llm = {cas.id: _resultat_baseline(cas, Decimal("999999"))}
    resultats_rag = {cas.id: _resultat_baseline(cas, None)}
    releves_manuels: dict[str, dict[str, str | None]] = {}

    rapport = generer_rapport(resultats_devolu, resultats_llm, resultats_rag, releves_manuels)

    ligne = _ligne_du_cas(rapport, cas.id)
    assert "❌" in ligne
    assert "999999" in ligne


def test_generer_rapport_marque_un_ecart_devolu() -> None:
    cas = _cas("01-socle")
    resultats_devolu = {cas.id: ResultatCas(cas=cas, ecarts=("total_droits : 0 != 31388.70",))}
    resultats_llm = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}
    resultats_rag = {cas.id: _resultat_baseline(cas, cas.attendu.total_droits)}

    rapport = generer_rapport(resultats_devolu, resultats_llm, resultats_rag, {})

    ligne = _ligne_du_cas(rapport, cas.id)
    colonnes = [c.strip() for c in ligne.strip("|").split("|")]
    # Colonnes : Cas | Attendu | Dévolu | LLM seul | RAG vectoriel | Simulateurs
    assert colonnes[2] == "❌"
