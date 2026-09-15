"""Export du schéma OpenAPI — publié en artefact CI et consommé par le front (décision D11).

`create_app()` construit l'application sans effet de bord (voir sa docstring) : aucune connexion
Redis ni référentiel n'est nécessaire pour extraire le schéma, seulement pour répondre aux
requêtes elles-mêmes — l'export tourne donc sans aucun service externe démarré.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from devolu.main import create_app
from devolu.settings import Settings

_CHEMIN_SORTIE = Path(__file__).parent.parent / "openapi.json"


def main() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        env="ci",
        millesime_referentiel="2026-09-15",
    )
    app = create_app(settings)
    schema = app.openapi()
    texte = json.dumps(schema, indent=2, ensure_ascii=False) + "\n"
    _CHEMIN_SORTIE.write_text(texte, encoding="utf-8")
    print(f"poe openapi : schéma écrit dans {_CHEMIN_SORTIE}", file=sys.stderr)


if __name__ == "__main__":
    main()
