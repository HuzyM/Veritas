"""Serve a read-only preview of the committed synthetic shipping evidence."""

import argparse
import getpass
import hashlib
import json
import os
import ssl
import subprocess
import warnings
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Never

import uvicorn
from fastapi import FastAPI
from fastapi.routing import APIRoute

from backend.api import create_app
from backend.web import mount_client

HOST = "127.0.0.1"
PORT = 18444
ORIGIN = f"https://{HOST}:{PORT}"
OPENSSL = Path(r"C:\Program Files\Git\usr\bin\openssl.exe")
RUN_ID = "134941a7-5bdd-4a28-adb7-568c03a2e458"

# Admit only the UI shell, its assets, owner session operations and report reads.
ROUTES = {
    ("GET", "/"),
    ("GET", "/assets/{name}"),
    ("POST", "/v1/session"),
    ("DELETE", "/v1/session"),
    ("GET", "/v1/investigations"),
    ("GET", "/v1/investigations/{run}"),
    ("GET", "/v1/investigations/{run}/events"),
    ("GET", "/v1/investigations/{run}/artifacts/{key}"),
}

REPORT_FIELDS = (
    "base",
    "head",
    "rule",
    "scope",
    "inputs",
    "python",
    "coverage",
    "expected",
    "base_sha256",
    "head_sha256",
    "limitations",
    "image_sha256",
    "inputs_sha256",
    "classification",
    "harness_sha256",
    "violations_cents",
    "pytest_exit_codes",
    "interpreter_sha256",
    "dependencies_sha256",
    "python_runtime_sha256",
)


class PreviewStore:
    """Expose a fixed snapshot through the workspace store protocol."""

    def __init__(self, site: Path = Path(".")) -> None:
        capture = json.loads(
            (site / "examples/phase2.json").read_text(encoding="utf-8")
        )
        report = {key: capture[key] for key in REPORT_FIELDS}
        # Match the workspace report digest without importing the database store.
        canonical = json.dumps(
            [RUN_ID, report], sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        self._snapshot: dict[str, object] = {
            "id": RUN_ID,
            "rule": report["rule"],
            "status": "completed",
            "version": 3,
            "report": report,
            "report_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
            "stale": False,
            "decisions": [],
        }

    def recent(self) -> list[dict[str, object]]:
        return [deepcopy(self._snapshot)]

    def get(self, run: str) -> dict[str, object] | None:
        return deepcopy(self._snapshot) if run == RUN_ID else None

    def events(self, run: str, after: int) -> list[dict[str, object]]:
        if run != RUN_ID:
            return []
        return [
            {"seq": seq, "status": status}
            for seq, status in enumerate(("queued", "acquiring", "completed"), start=1)
            if seq > after
        ]

    def enqueue(self, key: str, rule: str | None) -> Never:
        raise RuntimeError("Preview evidence is read-only.")

    def cancel(self, run: str) -> Never:
        raise RuntimeError("Preview evidence is read-only.")

    def decide(self, run: str, version: int, action: str, reason: str) -> Never:
        raise RuntimeError("Preview evidence is read-only.")


def create_preview(password: str, revision: str, site: Path = Path(".")) -> FastAPI:
    app = create_app(PreviewStore(site), password, ORIGIN)
    mount_client(app, site / "web/dist", revision=revision)
    app.router.routes[:] = [
        route
        for route in app.router.routes
        if isinstance(route, APIRoute)
        and route.methods
        and all((method, route.path) in ROUTES for method in route.methods)
    ]
    return app


@contextmanager
def preview_tls() -> Iterator[tuple[Path, Path]]:
    with TemporaryDirectory(prefix="veritas-preview-") as directory:
        root = Path(directory)
        cert, key = root / "cert.pem", root / "key.pem"
        subprocess.run(
            [
                str(OPENSSL),
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                f"/CN={HOST}",
                "-addext",
                f"subjectAltName=IP:{HOST}",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            env={
                name: os.environ[name]
                for name in ("SystemRoot", "TEMP", "TMP")
                if name in os.environ
            },
            check=True,
            timeout=15,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        yield cert, key


def serve_preview(app: FastAPI) -> None:
    with preview_tls() as (cert, key):
        der = ssl.PEM_cert_to_DER_cert(cert.read_text(encoding="ascii"))
        print(f"Certificate SHA-256 {hashlib.sha256(der).hexdigest()}", flush=True)
        print("Press Ctrl+C to stop the preview.", flush=True)
        uvicorn.run(
            app,
            host=HOST,
            loop="asyncio:SelectorEventLoop",
            port=PORT,
            ssl_keyfile=str(key),
            ssl_certfile=str(cert),
            access_log=False,
            proxy_headers=False,
            ws="none",
        )


def main(argv: Sequence[str] | None = None, *, site: Path = Path(".")) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True, help="full verified staging SHA")
    options = parser.parse_args(argv)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Temporary owner password (20-512 characters): ")
    except (EOFError, getpass.GetPassWarning):
        parser.error("Use an interactive terminal for the temporary owner password.")
    try:
        app = create_preview(password, options.revision, site)
    except ValueError as error:
        parser.error(str(error))
    serve_preview(app)


if __name__ == "__main__":
    main()
