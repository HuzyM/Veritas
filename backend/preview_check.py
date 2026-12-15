"""Local Windows smoke test, no database, worker, provider or credential file."""

import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from threading import Thread

import uvicorn

from backend.preview import HOST, PORT, create_preview, preview_tls


def check(revision: str) -> None:
    staged = os.environ.get("VITE_STAGING_REVISION") == revision
    password = secrets.token_urlsafe(32)
    app = create_preview(password, revision)
    with preview_tls() as (cert, key):
        server = uvicorn.Server(
            uvicorn.Config(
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
        )
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                if not thread.is_alive():
                    raise RuntimeError("Preview did not bind")
                time.sleep(0.1)
            if not server.started:
                raise RuntimeError("Preview startup timeout")
            Path("reports").mkdir(exist_ok=True)
            subprocess.run(
                ["node", "tests/preview.mjs"],
                check=True,
                timeout=60,
                input=json.dumps(
                    [password, cert.read_text(), revision, staged]
                ).encode(),
                env={
                    k: os.environ[k]
                    for k in ("SystemRoot", "PATH", "TEMP", "TMP")
                    if k in os.environ
                },
            )
        finally:
            server.should_exit = True
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError("Preview did not stop")


if __name__ == "__main__":
    check(sys.argv[1])
