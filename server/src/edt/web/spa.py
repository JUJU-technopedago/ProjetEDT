"""Service de la SPA compilée : fichiers statiques, repli sur ``index.html``.

- ``/api`` et ``/api/*`` ne sont jamais servis ici : 404 JSON ``RESSOURCE_INTROUVABLE``.
- ``/assets/*`` (noms à empreinte) : cache d'un an, ``immutable`` ; absent : 404.
- Tout autre chemin sans fichier : ``index.html`` (routes du routeur React), ``no-cache``.
"""

from __future__ import annotations

from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

INDEX = "index.html"
ASSETS_PREFIX = "/assets/"
IMMUTABLE = "public, max-age=31536000, immutable"
NO_CACHE = "no-cache"


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class SpaStaticFiles(StaticFiles):
    def __init__(self, directory: Path) -> None:
        index = directory / INDEX
        if not index.is_file():
            raise RuntimeError(f"EDT_SPA_DIR : {index} introuvable (SPA non compilée ?).")
        super().__init__(directory=directory, html=False, check_dir=True)
        self.index = index

    async def get_response(self, path: str, scope: Scope) -> Response:
        request_path: str = scope.get("path", "")
        if _is_api(request_path):
            raise HTTPException(status_code=404)
        is_asset = request_path.startswith(ASSETS_PREFIX)
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or is_asset:
                raise
            response = FileResponse(self.index)
        response.headers["Cache-Control"] = IMMUTABLE if is_asset else NO_CACHE
        return response
