"""Le contrat d'API est `openapi.json` (décision D11) : ce test compare le schéma généré depuis
`create_app()` à un instantané versionné (`tests/contract/openapi_snapshot.json`) — toute
divergence doit être une rupture *intentionnelle*, jamais un effet de bord non remarqué d'un
changement de schéma ailleurs dans le dépôt.

`openapi.json` lui-même (racine du dépôt, produit par `poe openapi`) est un artefact reconstruit,
non versionné (voir `.gitignore`) — l'instantané de ce test-ci est un fichier distinct, dédié,
volontairement commité, pour que ce test tourne sans dépendre d'un `poe openapi` préalable.

Pour mettre à jour l'instantané après un changement de schéma volontaire, régénérer
`openapi_snapshot.json` avec `_schema_actuel()` (indent=2, ensure_ascii=False, sort_keys=True) et
le committer — voir l'implémentation de `test_le_schema_openapi_correspond_a_linstantane_verse`
pour la forme exacte attendue.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from devolu.main import create_app
from devolu.settings import Settings

_CHEMIN_INSTANTANE = Path(__file__).parent / "openapi_snapshot.json"


def _schema_actuel() -> dict[str, Any]:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    return create_app(settings).openapi()


def test_le_schema_openapi_correspond_a_linstantane_verse() -> None:
    actuel = json.loads(json.dumps(_schema_actuel(), sort_keys=True))
    instantane = json.loads(_CHEMIN_INSTANTANE.read_text(encoding="utf-8"))

    assert actuel == instantane, (
        "Le schéma OpenAPI a changé sans mise à jour de "
        f"{_CHEMIN_INSTANTANE.relative_to(Path.cwd())} — si ce changement est voulu, "
        "régénérer l'instantané (voir la docstring de ce module) et le committer."
    )


def test_toutes_les_routes_de_calcul_exigent_un_corps_de_requete() -> None:
    """Garde-fou de conception, pas seulement de non-régression : chaque route `POST /v1/...` de
    calcul doit exiger `SimulationRequest` dans son corps — sans état côté serveur (décision D1),
    aucune route de calcul ne doit pouvoir s'appuyer sur autre chose que ce corps."""
    schema = _schema_actuel()
    routes_post = [
        chemin
        for chemin, methodes in schema["paths"].items()
        if chemin.startswith("/v1/") and "post" in methodes
    ]
    assert routes_post, "aucune route POST /v1/... trouvée dans le schéma"
    for chemin in routes_post:
        operation = schema["paths"][chemin]["post"]
        assert operation.get("requestBody") is not None, f"{chemin} n'exige aucun corps"
