"""Les 9 cas du jeu de référence (phase P1) valident le schéma, ont des ids uniques, et chacun
porte au moins une source et une feuille de calcul lisible (`<id>.md`) — voir CLAUDE.md,
« Où trouver quoi » : un cas sans sa feuille de calcul n'est jamais considéré vérifié.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from eval.schema import CasEval

RACINE_CAS = Path(__file__).parent.parent.parent / "eval" / "cases"


def _fichiers_json() -> list[Path]:
    fichiers = sorted(RACINE_CAS.glob("*.json"))
    assert fichiers, f"aucun fichier .json trouvé dans {RACINE_CAS}"
    return fichiers


def _charger(chemin: Path) -> CasEval:
    return CasEval.model_validate_json(chemin.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tous_les_cas() -> list[CasEval]:
    return [_charger(f) for f in _fichiers_json()]


def test_au_moins_neuf_cas_pour_le_perimetre_poc(tous_les_cas: list[CasEval]) -> None:
    assert len(tous_les_cas) >= 9


@pytest.mark.parametrize("chemin", _fichiers_json(), ids=lambda p: p.stem)
def test_chaque_cas_valide_le_schema(chemin: Path) -> None:
    cas = _charger(chemin)
    assert cas.id == chemin.stem, "l'id du cas doit correspondre au nom du fichier"


def test_ids_uniques(tous_les_cas: list[CasEval]) -> None:
    ids = [c.id for c in tous_les_cas]
    assert len(ids) == len(set(ids))


def test_chaque_cas_porte_au_moins_une_source(tous_les_cas: list[CasEval]) -> None:
    for cas in tous_les_cas:
        assert len(cas.sources) >= 1, f"{cas.id} n'a aucune source"


def test_chaque_cas_a_sa_feuille_de_calcul(tous_les_cas: list[CasEval]) -> None:
    """Un cas sans `<id>.md` n'est jamais considéré vérifié (CLAUDE.md)."""
    for cas in tous_les_cas:
        feuille = RACINE_CAS / f"{cas.id}.md"
        assert feuille.exists(), f"{cas.id} n'a pas de feuille de calcul {feuille.name}"
        assert feuille.stat().st_size > 0


def test_les_cas_a_verifier_portent_une_note(tous_les_cas: list[CasEval]) -> None:
    """Le validator du schéma l'impose déjà à la construction ; ce test documente l'attente au
    niveau du jeu de référence lui-même, pour qu'elle survive même si le validator change."""
    for cas in tous_les_cas:
        if cas.statut == "a_verifier":
            assert cas.note, f"{cas.id} est a_verifier sans note explicative"


def test_les_cas_verifies_ne_portent_pas_le_statut_a_verifier_par_erreur(
    tous_les_cas: list[CasEval],
) -> None:
    """Filet de sécurité grossier : au moins un cas doit être `verifie` (sinon `poe eval`,
    phase P4, n'aurait jamais de score à afficher)."""
    assert any(c.statut == "verifie" for c in tous_les_cas)


def test_familles_couvertes(tous_les_cas: list[CasEval]) -> None:
    """Les familles de cas annoncées par le plan (.claude/TODO.md, §0 ter) sont bien représentées :
    socle, régime matrimonial, représentation (x2), rappel fiscal (x2), assurance-vie,
    démembrement, famille recomposée."""
    familles = {c.famille for c in tous_les_cas}
    attendu = {
        "socle",
        "regime",
        "representation",
        "rappel",
        "assurance_vie",
        "demembrement",
        "recomposee",
    }
    assert attendu <= familles, f"familles manquantes : {attendu - familles}"


def test_json_brut_ne_contient_pas_de_flottant_pour_une_quote_part(
    tous_les_cas: list[CasEval],
) -> None:
    """Décision D4 (ADR-004) : une quote-part civile est une fraction textuelle ("1/3"), jamais
    un nombre. On le vérifie ici sur le JSON brut, pas seulement sur le type Python, pour attraper
    une régression où quelqu'un écrirait `"claire": 0.25` à la main."""
    for chemin in _fichiers_json():
        brut = json.loads(chemin.read_text(encoding="utf-8"))
        for ref, valeur in brut["attendu"]["quotes_parts"].items():
            assert isinstance(valeur, str), (
                f"{chemin.stem} : quote-part de {ref!r} n'est pas une chaîne ({valeur!r})"
            )
