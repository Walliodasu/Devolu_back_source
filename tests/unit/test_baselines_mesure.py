"""`eval.baselines.mesure` juge les deux baselines LLM au même bar que Dévolu lui-même
(« au centime », voir `eval/harness.py`). Deux points sont critiques à couvrir sans appel réseau :

- `extraire_montant` doit lire un montant français typique (espace insécable fine en séparateur de
  milliers, virgule en séparateur décimal — ce que produit une reformulation LLM en français) sans
  jamais renvoyer un nombre halluciné en cas de réponse vide.
- `ResultatBaseline.correct` doit être un vrai test d'égalité stricte, `None` inclus : un LLM qui ne
  répond par aucun nombre ne doit jamais compter comme correct par accident (`None == Decimal(...)`
  est déjà `False` en Python, mais c'est le genre d'invariant qu'on fige par un test plutôt que de
  le supposer).

Une adversarial case est ajoutée en plus de la liste attendue par la consigne : une réponse qui
commence par le millésime de la date (« En 2026, ... ») avant le vrai montant. `extraire_montant`
prend le premier nombre trouvé — le module l'assume explicitement par construction (le prompt
demande « uniquement le montant total »), donc ce test documente la limite plutôt que de prétendre
qu'elle n'existe pas (voir le rapport de revue pour la discussion du risque en conditions réelles).

Risque signalé par la vérification indépendante (`.claude/TODO.md`, L8) et corrigé depuis : le
point comme séparateur de milliers (convention européenne, ex. `"31.388,70"`) se lisait tronqué
(`31.388`) avant que `_normaliser_montant` ne décide, pour chaque séparateur, s'il s'agit d'un
regroupement de milliers ou de la décimale — les cas ci-dessous couvrent les quatre conventions
plausibles (anglaise, française à l'espace, française au point, un gros montant à deux séparateurs)
plus le cas sans aucune décimale (`"12.345"`, un regroupement de milliers, pas `12,345`)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from eval.baselines.mesure import ResultatBaseline, executer_baseline, extraire_montant
from eval.harness import charger_cas

from tests.helpers_llm import LLMFactice

_ESPACE_INSECABLE_FINE = chr(0x202F)


@pytest.mark.parametrize(
    ("reponse", "attendu"),
    [
        ("31388.70", Decimal("31388.70")),
        ("12345", Decimal("12345")),
        (f"31{_ESPACE_INSECABLE_FINE}388,70", Decimal("31388.70")),
        ("31 388,70", Decimal("31388.70")),
        ("31.388,70", Decimal("31388.70")),
        ("31,388.70", Decimal("31388.70")),
        ("1.234.567,89", Decimal("1234567.89")),
        ("12.345", Decimal("12345")),
        ("Le montant total est de 12345.67 euros.", Decimal("12345.67")),
        ("Je ne peux pas déterminer ce montant sans plus d'informations.", None),
        ("", None),
    ],
)
def test_extraire_montant(reponse: str, attendu: Decimal | None) -> None:
    assert extraire_montant(reponse) == attendu


def test_extraire_montant_documente_la_limite_du_premier_nombre_trouve() -> None:
    """Le millésime de la date, mentionné par le LLM avant sa réponse, est lu comme le montant —
    limite connue du choix « premier nombre » (voir docstring du module)."""
    reponse = "En 2026, le montant total des droits est de 31388.70 euros."

    assert extraire_montant(reponse) == Decimal("2026")


def test_resultat_baseline_correct_compare_au_centime() -> None:
    cas = charger_cas()[0]
    resultat = ResultatBaseline(
        cas=cas,
        reponse_brute="peu importe",
        montant_obtenu=cas.attendu.total_droits,
        montant_attendu=cas.attendu.total_droits,
    )

    assert resultat.correct is True


def test_resultat_baseline_incorrect_sur_un_ecart_meme_minime() -> None:
    cas = charger_cas()[0]
    resultat = ResultatBaseline(
        cas=cas,
        reponse_brute="peu importe",
        montant_obtenu=cas.attendu.total_droits + Decimal("0.01"),
        montant_attendu=cas.attendu.total_droits,
    )

    assert resultat.correct is False


def test_resultat_baseline_incorrect_quand_aucun_montant_n_a_ete_extrait() -> None:
    cas = charger_cas()[0]
    resultat = ResultatBaseline(
        cas=cas,
        reponse_brute="Je ne sais pas.",
        montant_obtenu=None,
        montant_attendu=cas.attendu.total_droits,
    )

    assert resultat.correct is False


def test_executer_baseline_exclut_le_cas_a_verifier() -> None:
    """Même exclusion que `poe eval` (voir `eval/harness.py`) : le cas `12-bel-enfant`, marqué
    `a_verifier` (ADR-015), ne doit jamais entrer dans le score d'une baseline."""
    llm = LLMFactice()

    def _evaluer(cas, llm):
        return ResultatBaseline(
            cas=cas,
            reponse_brute="",
            montant_obtenu=cas.attendu.total_droits,
            montant_attendu=cas.attendu.total_droits,
        )

    resultats = executer_baseline(_evaluer, llm)

    ids = {r.cas.id for r in resultats}
    assert "12-bel-enfant" not in ids
    assert all(r.cas.statut == "verifie" for r in resultats)
