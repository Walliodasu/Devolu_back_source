"""Critère de sortie du CDC, semaine 8 : « l'agent adverse détecte une donation oubliée et relance
une question pertinente ». Rejoué sur le cas 05 du jeu de référence (donation de 80 000 € à 12
ans) : privé de sa donation, l'agent adverse relance ; avec la donation, il ne relance pas — zéro
faux positif, condition explicitement exigée par `.claude/TODO.md`, L7."""

from __future__ import annotations

import dataclasses

from devolu.agents.nodes.adversary import detecter
from tests.helpers_golden import charger_cas, construire_family_graph


def test_donation_oubliee_declenche_une_relance() -> None:
    cas = charger_cas("05-donation-12-ans")
    graphe = construire_family_graph(cas.entree)
    sans_donation = dataclasses.replace(graphe, donations=())

    constats = detecter(sans_donation, cas.entree.defunt)

    codes = [c.code for c in constats]
    assert "aucune_donation" in codes


def test_donation_declaree_ne_declenche_aucune_relance() -> None:
    cas = charger_cas("05-donation-12-ans")
    graphe = construire_family_graph(cas.entree)
    assert graphe.donations, "le cas 05 doit porter sa donation pour que ce test soit probant"

    constats = detecter(graphe, cas.entree.defunt)

    codes = [c.code for c in constats]
    assert "aucune_donation" not in codes
