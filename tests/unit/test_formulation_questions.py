"""L'objet d'une question est décidé en Python ; le LLM ne fait que la formuler. Constaté en ligne
avec Amazon Nova : sans objet explicite, l'âge de l'usufruitier n'était jamais demandé."""

from __future__ import annotations

import pytest

from devolu.agents.nodes.adversary import _DEMANDES, _GABARITS_FAIT, Constat, formuler_relance


class _LLMEspion:
    def __init__(self, reponse: str = "Question ?") -> None:
        self.reponse = reponse
        self.prompt = ""

    def completion(self, *, alias: str, prompt: str) -> str:
        self.prompt = prompt
        return self.reponse


def _constat(code: str) -> Constat:
    contexte = {"bien": "bien1", "defunt": "paul", "auteur": "jean"}
    return Constat(code=code, fondement_article="CGI art. 669", bloquant=False, contexte=contexte)


def test_chaque_constat_dit_quoi_demander() -> None:
    assert _DEMANDES.keys() == _GABARITS_FAIT.keys()


def test_l_age_de_l_usufruitier_est_explicitement_demande() -> None:
    llm = _LLMEspion()
    formuler_relance(_constat("age_usufruitier"), llm)  # type: ignore[arg-type]

    assert "Demande-lui l'âge de l'usufruitier du bien bien1." in llm.prompt


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("### Relance\n\nQuel est l'âge de **marie** ?", "Relance\n\nQuel est l'âge de marie ?"),
        ("  Le bien `bien1` ?\n", "Le bien bien1 ?"),
        ("Le bien appart_paris_2 ?", "Le bien appart_paris_2 ?"),
    ],
)
def test_le_markdown_restant_est_retire(brut: str, attendu: str) -> None:
    llm = _LLMEspion(brut)

    assert formuler_relance(_constat("aucune_donation"), llm) == attendu  # type: ignore[arg-type]
