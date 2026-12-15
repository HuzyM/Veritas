"""Serve only the built application shell and Vite assets, never the project tree."""

import re
import stat
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import HTMLResponse

from backend.api import Failure


def _regular(path: Path, *, directory: bool = False) -> None:
    info = path.lstat()
    if (
        path.is_symlink()
        or path.is_junction()
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or (
            not stat.S_ISDIR(info.st_mode)
            if directory
            else (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1)
        )
    ):
        raise ValueError("Unexpected client build entry")


def mount_client(app: FastAPI, root: Path, *, revision: str | None = None) -> None:
    if revision is not None and not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Pass the full Git SHA of the verified staging revision.")

    _regular(root.parent, directory=True)
    _regular(root, directory=True)
    _regular(root / "assets", directory=True)
    _regular(root / "index.html")
    shell = (root / "index.html").read_text(encoding="utf-8")
    if revision is not None:
        head, closing_tag, body = shell.partition("</head>")
        if not closing_tag:
            raise ValueError("The preview build is missing its closing head tag.")
        shell = (
            f'{head}<meta name="revision" content="{revision}">'
            f'<meta name="preview" content="readonly">{closing_tag}{body}'
        )
    assets = {}
    for path in (root / "assets").iterdir():
        if (
            re.fullmatch(r"[A-Za-z0-9_-]+\.(js|css)", path.name)
            and path.resolve().parent == root.resolve() / "assets"
            and not path.is_symlink()
        ):
            _regular(path)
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
