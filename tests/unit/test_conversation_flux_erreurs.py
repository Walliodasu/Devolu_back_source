"""`api.routers.conversation._flux` doit toujours convertir une exception levée par
`graphe.invoke(...)` en événement SSE `erreur`, jamais laisser la connexion se rompre sans
explication (voir sa docstring : une fois le statut 200 envoyé, les gestionnaires d'erreur
globaux d'`api.errors` ne peuvent plus s'appliquer).

Trouvé en vérification indépendante (P6) : `_flux` ne rattrapait que `ConfigurationNonGeree` et
`DomainError` — un `langgraph.errors.GraphRecursionError` (déclenché par le bug de non-terminaison
sur le constat `regime_matrimonial`, voir `tests/unit/test_graph_termination.py`) n'est ni l'un ni
l'autre et se serait propagé tel quel. Corrigé par un `except Exception` générique, symétrique du
gestionnaire `_fallback` d'`api.errors` — ce test verrouille ce comportement avec un graphe factice
qui lève n'importe quelle exception, sans dépendre du bug de terminaison lui-même."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from devolu.agents.state import etat_initial
from devolu.api.routers.conversation import _flux
from devolu.api.schemas.entree import ArbreFamilial, Bien, LienEnfant, Personne, SimulationRequest

AS_OF = date(2026, 9, 15)


class _GrapheFactice:
    """Un graphe factice dont `invoke` lève l'exception fournie — pour vérifier `_flux` sans
    dépendre d'un scénario réel qui la déclenche."""

    def __init__(self, exception: Exception) -> None:
        self._exception = exception

    def invoke(self, _entree: object, _config: object) -> object:
        raise self._exception


def _evenements(flux: Any) -> list[tuple[str, dict[str, object]]]:
    texte = "".join(flux)
    resultat = []
    nom = None
    for ligne in texte.splitlines():
        if ligne.startswith("event: "):
            nom = ligne.removeprefix("event: ")
        elif ligne.startswith("data: ") and nom is not None:
            resultat.append((nom, json.loads(ligne.removeprefix("data: "))))
    return resultat


def _config_et_etat() -> tuple[dict[str, object], object]:
    case = SimulationRequest(
        defunt="paul",
        as_of=AS_OF,
        famille=ArbreFamilial(
            personnes=[Personne(ref="paul", vivant=False), Personne(ref="alice", vivant=True)],
            liens_enfant=[LienEnfant(enfant="alice", parent="paul")],
        ),
        biens=[Bien(ref="bien1", proprietaire="paul", valeur_pleine_propriete="100000")],
    )
    etat = etat_initial(case, "paul", AS_OF, option_conjoint=None)
    return {"configurable": {"thread_id": "flux-erreurs"}}, etat


def test_exception_generique_devient_un_evenement_erreur() -> None:
    """Le cas que le correctif cible précisément : une exception qui n'est ni
    `ConfigurationNonGeree` ni `DomainError` (ex. `GraphRecursionError`, `RuntimeError`...)."""
    config, etat = _config_et_etat()
    evenements = _evenements(_flux(_GrapheFactice(RuntimeError("boum")), etat, config))

    noms = [nom for nom, _ in evenements]
    assert noms == ["erreur"]
    assert evenements[0][1]["type"] == "https://devolu.app/erreurs/erreur-interne"


def test_recursion_error_langgraph_devient_un_evenement_erreur() -> None:
    """Le déclencheur réel constaté lors de l'audit : `langgraph.errors.GraphRecursionError`."""
    from langgraph.errors import GraphRecursionError

    config, etat = _config_et_etat()
    evenements = _evenements(
        _flux(_GrapheFactice(GraphRecursionError("recursion limit reached")), etat, config)
    )

    noms = [nom for nom, _ in evenements]
    assert noms == ["erreur"]
    assert evenements[0][1]["type"] == "https://devolu.app/erreurs/erreur-interne"
