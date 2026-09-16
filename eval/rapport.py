"""Le tableau comparatif à quatre colonnes — **le livrable le plus important du projet pour un
recruteur** (CDC §2.9, `.claude/TODO.md` L8) : Dévolu / LLM seul / RAG vectoriel / simulateurs
gratuits en ligne, sur les cas `verifie` du jeu de référence.

Les deux premières baselines (`eval/baselines/llm_seul.py`, `eval/baselines/rag_vectoriel.py`)
tournent ici. La colonne « simulateurs » est manuelle par nature (décision Q2 : Wassim relève les
cas 01 à 03 sur deux simulateurs gratuits en ligne, une trentaine de minutes — c'est l'oracle de
calibration du CDC §2.9) et vit dans `eval/simulateurs_manuels.json`, jamais inventée ici : une
case sans relevé s'affiche « à renseigner », jamais une valeur supposée — même NFR « aveu
d'ignorance » appliquée à l'outillage d'évaluation lui-même.

Cible de `poe eval-rapport` (voir `pyproject.toml`). Écrit `eval/rapport.md` (artefact reconstruit,
gitignored — voir `.gitignore`). Nécessite une clé LLM configurée (voir `llm_seul.py`,
`rag_vectoriel.py`) : sans elle, les deux colonnes baseline échouent à l'appel réseau plutôt que de
produire un résultat silencieusement faux.
"""

from __future__ import annotations

import json
from pathlib import Path

from devolu.adapters.llm.router import LiteLLMRouter
from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.settings import get_settings
from eval.baselines import llm_seul, rag_vectoriel
from eval.baselines.mesure import ResultatBaseline
from eval.harness import ResultatCas, charger_cas
from eval.harness import evaluer_cas as evaluer_cas_devolu
from eval.schema import CasEval

_CHEMIN_SORTIE = Path(__file__).parent / "rapport.md"
_CHEMIN_MANUEL = Path(__file__).parent / "simulateurs_manuels.json"


def _charger_releves_manuels() -> dict[str, dict[str, str | None]]:
    donnees = json.loads(_CHEMIN_MANUEL.read_text(encoding="utf-8"))
    donnees.pop("_note", None)
    return donnees


def _colonne_devolu(resultat: ResultatCas) -> str:
    return "✅" if resultat.au_centime else "❌"


def _colonne_baseline(resultat: ResultatBaseline) -> str:
    return "✅" if resultat.correct else f"❌ ({resultat.montant_obtenu} €)"


def _colonne_simulateurs(releve: dict[str, str | None] | None) -> str:
    if releve is None:
        return "—"
    valeurs = [releve.get("simulateur_a"), releve.get("simulateur_b")]
    renseignees = [v for v in valeurs if v is not None]
    if not renseignees:
        return "à renseigner"
    return " / ".join(f"{v} €" for v in renseignees)


def generer_rapport(
    resultats_devolu: dict[str, ResultatCas],
    resultats_llm_seul: dict[str, ResultatBaseline],
    resultats_rag: dict[str, ResultatBaseline],
    releves_manuels: dict[str, dict[str, str | None]],
) -> str:
    lignes = [
        "# Comparatif — Dévolu / LLM seul / RAG vectoriel / simulateurs gratuits",
        "",
        "Score « au centime » sur les cas vérifiés du jeu de référence "
        "(voir `eval/cases/*.json`) :",
        "",
        f"- **Dévolu** : {sum(1 for r in resultats_devolu.values() if r.au_centime)}"
        f"/{len(resultats_devolu)}",
        f"- **LLM seul** : {sum(1 for r in resultats_llm_seul.values() if r.correct)}"
        f"/{len(resultats_llm_seul)}",
        f"- **RAG vectoriel** : {sum(1 for r in resultats_rag.values() if r.correct)}"
        f"/{len(resultats_rag)}",
        "",
        "| Cas | Attendu | Dévolu | LLM seul | RAG vectoriel | Simulateurs |",
        "|---|---|---|---|---|---|",
    ]
    for id_cas in resultats_devolu:
        attendu = resultats_devolu[id_cas].cas.attendu.total_droits
        lignes.append(
            f"| `{id_cas}` | {attendu} € "
            f"| {_colonne_devolu(resultats_devolu[id_cas])} "
            f"| {_colonne_baseline(resultats_llm_seul[id_cas])} "
            f"| {_colonne_baseline(resultats_rag[id_cas])} "
            f"| {_colonne_simulateurs(releves_manuels.get(id_cas))} |"
        )
    lignes.append("")
    lignes.append(
        "**Ce que chaque baseline rate sans le signaler** — contrairement à Dévolu, ni « LLM "
        "seul » ni « RAG vectoriel » ne lèvent d'équivalent à `ConfigurationNonGeree` : une "
        "réponse fausse ressort avec la même confiance apparente qu'une réponse juste, sur "
        "n'importe quel cas ci-dessus marqué ❌."
    )
    return "\n".join(lignes)


def main() -> None:
    referentiel = ReferentielSnapshot()
    llm = LiteLLMRouter(get_settings())
    cas_verifies: list[CasEval] = [c for c in charger_cas() if c.statut == "verifie"]

    resultats_devolu = {c.id: evaluer_cas_devolu(c, referentiel) for c in cas_verifies}
    resultats_llm_seul = {c.id: llm_seul.evaluer_cas(c, llm) for c in cas_verifies}
    index_rag = rag_vectoriel.IndexTfIdf(rag_vectoriel.charger_corpus())
    resultats_rag = {c.id: rag_vectoriel.evaluer_cas(c, llm, index_rag) for c in cas_verifies}
    releves_manuels = _charger_releves_manuels()

    rapport = generer_rapport(resultats_devolu, resultats_llm_seul, resultats_rag, releves_manuels)
    _CHEMIN_SORTIE.write_text(rapport, encoding="utf-8")
    print(rapport)


if __name__ == "__main__":
    main()
