"""Self-contained Windows loopback demonstration. No browser trust changes."""

import json
import os
import secrets
import ssl
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx

ORIGIN = "https://127.0.0.1:18443"


def serve() -> None:
    import uvicorn

    from backend.api import create_app
    from backend.worker import configured_store

    app = create_app(configured_store(), os.environ.pop("VERITAS_OWNER"), ORIGIN)
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=18443,
        ssl_keyfile=os.environ["DEMO_KEY"],
        ssl_certfile=os.environ["DEMO_CERT"],
        access_log=False,
        log_level="error",
        proxy_headers=False,
    )


@contextmanager
def process(module: str, env: dict[str, str]) -> Iterator[None]:
    with subprocess.Popen(
        [sys.executable, "-m", module], env=env, stdin=subprocess.DEVNULL
    ) as child:
        try:
            yield
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)


def demo() -> None:
    scope = str(uuid4())
    env = {
        k: os.environ[k]
        for k in ("SystemRoot", "TEMP", "TMP", "PATH")
        if k in os.environ
    }
    env["VERITAS_WORKSPACE"] = scope
    api_url = os.environ["VERITAS_API_URL"]
    worker_url = os.environ["VERITAS_WORKER_URL"]
    with TemporaryDirectory() as tmp:
        cert, key = [str(Path(tmp) / name) for name in ("cert.pem", "key.pem")]
        subprocess.run(
            [
                r"C:\Program Files\Git\usr\bin\openssl.exe",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=127.0.0.1",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                key,
                "-out",
                cert,
            ],
            check=True,
            timeout=15,
            stderr=subprocess.DEVNULL,
        )
        ctx = ssl.create_default_context(cafile=cert)
        password = secrets.token_urlsafe(32)

        @contextmanager
        def api() -> Iterator[httpx.Client]:
            settings = {
                **env,
                "VERITAS_DATABASE_URL": api_url,
                "VERITAS_OWNER": password,
                "DEMO_KEY": key,
                "DEMO_CERT": cert,
            }
            with (
                process("backend.demo", settings),
                httpx.Client(
                    base_url=ORIGIN,
                    headers={"Origin": ORIGIN},
                    verify=ctx,
                    trust_env=False,
                ) as client,
            ):
                for _ in range(100):
                    try:
                        login = client.post(
                            "/v1/session", json={"password": password}
                        ).raise_for_status()
                        break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Local API unavailable")
                client.headers["X-CSRF-Token"] = login.json()["csrf"]
                yield client

        with api() as client:
            run = (
                client.post(
                    "/v1/investigations",
                    headers={"Idempotency-Key": "local-demo"},
                    json={"fixture": "shipping", "rule": "R7-v1"},
                )
                .raise_for_status()
                .json()["id"]
            )
            path = "/v1/investigations/" + run
            if "queued" not in client.get(path + "/events").raise_for_status().text:
                raise RuntimeError("Initial event missing")
        with (
            process("backend.worker", {**env, "VERITAS_DATABASE_URL": worker_url}),
            api() as fresh,
        ):
            for _ in range(480):
                row = fresh.get(path).raise_for_status().json()
                if row["status"] in ("completed", "partial"):
                    break
                time.sleep(0.25)
            events = (
                fresh.get(path + "/events", headers={"Last-Event-ID": "1"})
                .raise_for_status()
                .text
            )
            report = fresh.get(path + "/artifacts/report").raise_for_status().json()
            fresh.cookies.clear()
            denied = fresh.get(path + "/artifacts/report").status_code == 401
            resumed = (
                "queued" not in events
                and "acquiring" in events
                and "completed" in events
            )
            print(
                json.dumps(
                    {
                        **report,
                        "id": run,
                        "workspace": scope,
                        "restart": True,
                        "resume": resumed,
                        "anonymous_denied": denied,
                        "events": events,
                    },
                    indent=2,
                )
            )
            if not (
                denied
                and resumed
                and report["classification"] == "verified defect"
                and report["violations_cents"] == [5000]
            ):
                raise RuntimeError("Replay incomplete")


if __name__ == "__main__":
    if "DEMO_CERT" in os.environ:
        serve()
    else:
        demo()
