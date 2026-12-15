"""Self-contained Windows loopback demonstration. No browser trust changes."""

import getpass
import hashlib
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
    from backend.github import simulated_intake
    from backend.worker import configured_store

    store = configured_store()
    intake = (
        simulated_intake(store.db, store.w, secrets.token_bytes(32))
        if os.environ.get("VERITAS_CLIENT")
        else None
    )
    app = create_app(store, os.environ.pop("VERITAS_OWNER"), ORIGIN, intake=intake)
    if os.environ.get("VERITAS_CLIENT"):
        from backend.web import mount_client

        mount_client(app, Path("web/dist"))
    uvicorn.run(
        app,
        host="127.0.0.1",
        loop="asyncio:SelectorEventLoop",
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

        interactive = "--workspace" in sys.argv
        browser = "--browser-test" in sys.argv
        if interactive:
            password = getpass.getpass("Temporary owner password (20-512 characters): ")
            if not 20 <= len(password) <= 512:
                raise ValueError("Expected 20-512 characters")
        if interactive or browser:
            env["VERITAS_CLIENT"] = "1"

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

        if interactive or browser:
            with api() as client:
                if browser:
                    from uuid import UUID

                    from sqlalchemy import create_engine

                    from backend.store import Store

                    client.post(
                        "/v1/investigations",
                        headers={"Idempotency-Key": "partial"},
                        json={"fixture": "shipping", "rule": None},
                    ).raise_for_status()
                    db = create_engine(worker_url, hide_parameters=True)
                    queue = Store(db, UUID(scope))
                    job = queue.claim()
                    if not job or not queue.finish(
                        job,
                        {
                            "error": "fixture timeout",
                            "inputs": [4999, 5000, 5001],
                            "expected": None,
                            "base": [],
                            "head": [],
                            "classification": "inconclusive",
                            "limitations": ["Browser test control"],
                        },
                    ):
                        raise RuntimeError("Missing partial control")
                    db.dispose()
                with process(
                    "backend.worker", {**env, "VERITAS_DATABASE_URL": worker_url}
                ):
                    if browser:
                        subprocess.run(
                            ["node", "tests/browser.mjs"],
                            input=json.dumps(
                                [password, Path(cert).read_text()]
                            ).encode(),
                            env=env,
                            timeout=180,
                            check=True,
                        )
                    else:
                        print(
                            ORIGIN,
                            "Temporary certificate SHA256",
                            hashlib.sha256(
                                ssl.PEM_cert_to_DER_cert(Path(cert).read_text())
                            ).hexdigest(),
                        )
                        input("Press Enter to stop the workspace.")
            return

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
