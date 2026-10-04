"""La conversation demande la date de naissance du conjoint quand il recueille l'usufruit de la
totalité (CGI art. 669) — sans elle, R2 ne valorise pas la nue-propriété des enfants et la
conversation affichait un total à zéro (trouvé en vérification indépendante du front)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.agents.graph import construire_graphe
from devolu.agents.nodes.elicitor import _classer_date
from devolu.agents.state import etat_initial, fiscalite_de
from devolu.api.schemas.entree import (
    ArbreFamilial,
    Bien,
    LienConjoint,
    LienEnfant,
    Personne,
    SimulationRequest,
)
from tests.helpers_llm import LLMFactice

AS_OF = date(2026, 9, 15)


@pytest.mark.parametrize(
    ("reponse", "attendu"),
    [
        ("10/03/1956", date(1956, 3, 10)),
        ("Elle est née le 10-03-1956.", date(1956, 3, 10)),
        ("1956-03-10", date(1956, 3, 10)),
        ("le 1er mars 1956", date(1956, 3, 1)),
        ("10 Février 1956", date(1956, 2, 10)),
        ("70 ans", None),  # un âge ne dit pas si l'anniversaire est passé : jamais deviné
        ("31/02/1956", None),
        ("10/03/2030", None),  # postérieure au décès
        ("je ne sais pas", None),
    ],
)
def test_classer_date(reponse: str, attendu: date | None) -> None:
    assert _classer_date(reponse, AS_OF) == attendu


def _cas_01_usufruit() -> SimulationRequest:
    """Le cas 01 (eval/cases/01-socle.json) : Paul, Claire, Alice et Bruno, communauté, bien
    commun de 1 000 000 € ; Claire sans date de naissance."""
    return SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[
                Personne(ref="paul", vivant=False),
                Personne(ref="claire", vivant=True),
                Personne(ref="alice", vivant=True),
                Personne(ref="bruno", vivant=True),
            ],
            liens_enfant=[
                LienEnfant(enfant=e, parent=p)
                for e in ("alice", "bruno")
                for p in ("paul", "claire")
            ],
            liens_conjoint=[
                LienConjoint(epoux_a="paul", epoux_b="claire", regime="communaute_reduite_acquets")
            ],
        ),
        biens=[
            Bien(
                ref="bien1",
                proprietaire="paul",
                valeur_pleine_propriete=Decimal("1000000"),
                propre_ou_commun="commun",
            )
        ],
        option_conjoint="usufruit_total",
    )


def _converser(reponse_date: str, thread: str) -> tuple[dict[str, Any], list[str]]:
    graphe = construire_graphe(ReferentielSnapshot(), LLMFactice(), MemorySaver())
    etat = etat_initial(_cas_01_usufruit(), "paul", AS_OF, option_conjoint="usufruit_total")
    config = {"configurable": {"thread_id": thread}}
    codes: list[str] = []
    resultat = graphe.invoke(etat, config)
    for _ in range(10):
        interruptions = resultat.get("__interrupt__")
        if not interruptions:
            break
        code = interruptions[0].value["code"]
        codes.append(code)
        reponse = reponse_date if code == "date_naissance_conjoint" else "non"
        resultat = graphe.invoke(Command(resume=reponse), config)
    return resultat, codes


def test_la_date_de_naissance_est_demandee_puis_appliquee() -> None:
    resultat, codes = _converser("10/03/1956", "naissance-ok")

    assert codes[0] == "date_naissance_conjoint"
    assert resultat.get("termine") is True
    fiscalite = fiscalite_de(resultat)
    assert fiscalite is not None
    # Claire, 70 ans au décès : usufruit 4/10, nue-propriété 6/10 de 500 000 € = 300 000 € ;
    # 150 000 € par enfant, 50 000 € taxables, 8 194,35 € chacun (voir
    # test_r2_usufruit_conjoint.py, même calcul à la main).
    assert fiscalite.total == Decimal("16388.70")


def test_une_reponse_inclassable_n_invente_aucune_date() -> None:
    resultat, codes = _converser("je ne sais pas", "naissance-inconnue")

    assert "date_naissance_conjoint" in codes
    assert resultat.get("termine") is True
    avertissements = " ".join(resultat.get("avertissements", ()))
    assert "date de naissance" in avertissements
