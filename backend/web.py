"""Serve only the built application shell and Vite assets, never the project tree."""

import re
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse

from backend.api import Failure


def mount_client(app: FastAPI, root: Path) -> None:
    shell = (root / "index.html").read_text(encoding="utf-8")
    assets = {}
    for path in (root / "assets").iterdir():
        if (
            re.fullmatch(r"[A-Za-z0-9_-]+\.(js|css)", path.name)
            and path.resolve().parent == root.resolve() / "assets"
            and not path.is_symlink()
        ):
            assets[path.name] = path.read_bytes()

    @app.get("/")
    def index() -> HTMLResponse:
        return HTMLResponse(shell)

    @app.get("/assets/{name}")
    def asset(name: str) -> Response:
        if name not in assets:
            raise Failure(404, "not_found", "Unknown asset.")
        mime = "text/css" if name.endswith(".css") else "text/javascript"
        return Response(assets[name], media_type=mime)
