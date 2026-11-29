"""Écrit le schéma OpenAPI de l'application sur la sortie standard.

Usage : ``uv run python -m edt.web.openapi > openapi.json``
"""

from __future__ import annotations

import json
import sys

from edt.web.app import app


def main() -> None:
    json.dump(app.openapi(), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
