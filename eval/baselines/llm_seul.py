"""Baseline « LLM seul » (CDC §2.9, `.claude/TODO.md` L8) : les cas du jeu de référence posés en
langage naturel à un LLM, sans référentiel ni graphe familial. Le pari à vérifier : le LLM se
trompe silencieusement — sans jamais avouer son ignorance — là où Dévolu, sur les mêmes cas, soit
calcule juste, soit signale explicitement une configuration hors périmètre
(`ConfigurationNonGeree`).

Cible de `poe eval-llm-seul` (voir `pyproject.toml`). Nécessite une clé LLM configurée
(`DEVOLU_LLM_API_KEY`, voir `.env.example`) — contrairement à `poe eval`, cette baseline appelle
un vrai modèle et n'a donc aucune garantie de reproductibilité au centime près d'une exécution à
l'autre (le cache disque de `LiteLLMRouter` la stabilise seulement d'une exécution locale à
l'autre).
"""

from __future__ import annotations

from devolu.adapters.llm.router import LiteLLMRouter
from devolu.ports.llm import LLMRouter
from devolu.settings import get_settings
from eval.baselines.mesure import (
    ResultatBaseline,
    executer_baseline,
    extraire_montant,
    rapport_baseline,
)
from eval.baselines.recit import decrire_cas
from eval.schema import CasEval

_GABARIT = (
    "Voici la situation d'une succession en France, au {as_of}. Calcule le montant TOTAL des "
    "droits de succession dus, tous héritiers et bénéficiaires confondus, en application du "
    "droit français en vigueur à cette date.\n\n{recit}\n\n"
    "Réponds uniquement par le montant total en euros (un nombre), sans aucune explication."
)


def evaluer_cas(cas: CasEval, llm: LLMRouter) -> ResultatBaseline:
    prompt = _GABARIT.format(as_of=cas.entree.as_of.isoformat(), recit=decrire_cas(cas.entree))
    reponse = llm.completion(alias="strong", prompt=prompt)
    return ResultatBaseline(
        cas=cas,
        reponse_brute=reponse,
        montant_obtenu=extraire_montant(reponse),
        montant_attendu=cas.attendu.total_droits,
    )


def main() -> None:
    llm = LiteLLMRouter(get_settings())
    resultats = executer_baseline(evaluer_cas, llm)
    print(rapport_baseline("LLM seul", resultats))


if __name__ == "__main__":
    main()
