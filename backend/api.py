"""Authenticated, single-owner HTTP surface for the local investigator."""

import hashlib
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from hmac import compare_digest
from secrets import token_hex
from threading import Lock
from time import monotonic
from typing import Literal, Protocol
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.exceptions import HTTPException
from starlette.requests import ClientDisconnect

from backend.github import MAX_HOOK_BODY, IntakeError, IntakeService, Receipt

COOKIE = "__Host-veritas_session"
SESSION_SECONDS = 28_800
MAX_BODY = 4_096
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
IDEMPOTENCY_KEY = re.compile(r"[a-zA-Z0-9._-]{1,128}")
TOKEN = re.compile(r"[0-9a-f]{64}")
CONTENT_LENGTH = re.compile(r"[0-9]{1,19}")
EVENT_ID = re.compile(r"[0-9]{1,19}")
MAX_EVENT_ID = 2**63 - 1


class StoreProtocol(Protocol):
    """Persistence operations bound to the configured local owner's workspace."""

    def recent(self) -> list[dict[str, object]]: ...

    def decide(
        self, run: str, version: int, action: str, reason: str
    ) -> bool | None: ...

    def enqueue(self, key: str, rule: str | None) -> str: ...

    def get(self, run: str) -> dict[str, object] | None: ...

    def cancel(self, run: str) -> str | None: ...

    def events(self, run: str, after: int) -> list[dict[str, object]]: ...


class Login(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    password: str = Field(min_length=1, max_length=512)


class Target(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    repository: int = Field(gt=0, le=MAX_EVENT_ID)
    pr: int = Field(gt=0, le=MAX_EVENT_ID)


class Decision(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    finding: Literal["shipping"]
    version: int = Field(gt=0, lt=MAX_EVENT_ID)
    action: Literal["acknowledge", "dismiss"]
    reason: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")


class Investigation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    fixture: Literal["shipping"]
    rule: Literal["R7-v1", "R7-v2"] | None = None


@dataclass(frozen=True)
class Session:
    identity: bytes
    csrf: bytes
    expires: float


class Failure(Exception):
    def __init__(
        self, status: int, code: str, message: str, *, retryable: bool = False
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.retryable = retryable


def _invalid() -> Failure:
    return Failure(422, "invalid_input", "The request has invalid or missing fields.")


def _not_found() -> Failure:
    return Failure(404, "not_found", "The resource was not found.")


def _denied() -> Failure:
    return Failure(403, "forbidden", "The request was denied.")


def _unauthenticated() -> Failure:
    return Failure(401, "unauthenticated", "Sign in to continue.")


def _error(failure: Failure) -> JSONResponse:
    return JSONResponse(
        status_code=failure.status,
        content={
            "code": failure.code,
            "message": failure.message,
            "request_id": token_hex(16),
            "retryable": failure.retryable,
        },
    )


def _unique_object(entries: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in entries:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


async def _read_body(request: Request, limit: int) -> bytearray:
    lengths = request.headers.getlist("content-length")
    if lengths:
        if len(lengths) != 1 or not CONTENT_LENGTH.fullmatch(lengths[0]):
            raise _invalid()
        if int(lengths[0]) > limit:
            raise _invalid() if limit == 0 else _body_too_large()
    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > limit:
                raise _invalid() if limit == 0 else _body_too_large()
            body.extend(chunk)
    except ClientDisconnect:
        raise _invalid() from None
    return body


def _body_too_large() -> Failure:
    return Failure(413, "body_too_large", "The request body exceeds the size limit.")


async def _read_json[Model: BaseModel](request: Request, model: type[Model]) -> Model:
    content_types = request.headers.getlist("content-type")
    if (
        len(content_types) != 1
        or content_types[0].partition(";")[0].lower() != "application/json"
    ):
        raise _invalid()
    body = await _read_body(request, MAX_BODY)
    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object)
        return model.model_validate(data)
    except (RecursionError, ValidationError, ValueError):
        raise _invalid() from None


def _store_call[**Parameters, Result](
    operation: Callable[Parameters, Result],
    *args: Parameters.args,
    **kwargs: Parameters.kwargs,
) -> Result:
    try:
        return operation(*args, **kwargs)
    except Failure:
        raise
    except Exception:  # noqa: BLE001 - storage errors may contain credentials.
        raise Failure(
            503,
            "unavailable",
            "The local store is temporarily unavailable.",
            retryable=True,
        ) from None


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def _event(sequence: int, name: str, data: dict[str, object]) -> str:
    return f"id: {sequence}\nevent: {name}\ndata: {json.dumps(data)}\n\n"


def create_app(
    store: StoreProtocol,
    password: str,
    origin: str,
    *,
    intake: IntakeService | None = None,
) -> FastAPI:
    """Create a loopback-only application for one configured owner."""

    origin_parts = urlsplit(origin)
    if (
        origin_parts.scheme != "https"
        or origin_parts.hostname not in {"localhost", "127.0.0.1", "::1"}
        or origin != f"{origin_parts.scheme}://{origin_parts.netloc}"
        or origin_parts.username is not None
        or origin_parts.port == 0
    ):
        raise ValueError(
            "Configure an HTTPS loopback origin without credentials or a path."
        )
    if not 20 <= len(password) <= 512:
        raise ValueError("Configure a local owner password of 20 to 512 characters.")
    owner_digest = _digest(password)
    app = FastAPI(
        docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False
    )
    current: Session | None = None
    session_lock = Lock()

    @app.middleware("http")
    async def local_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        hosts = request.headers.getlist("host")
        origins = request.headers.getlist("origin")
        writes = request.method not in {"GET", "HEAD", "OPTIONS"}
        signed_hook = (
            intake is not None
            and request.method == "POST"
            and request.url.path == "/v1/hooks/github"
        )
        response: Response
        if (
            request.url.scheme != "https"
            or hosts != [origin_parts.netloc]
            or (((writes and not signed_hook) or origins) and origins != [origin])
        ):
            response = _error(_denied())
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
            + (
                "; script-src 'self'; style-src 'self'; connect-src 'self'"
                if request.url.path == "/"
                else ""
            )
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(Failure)
    async def expected_failure(_: Request, failure: Failure) -> JSONResponse:
        return _error(failure)

    @app.exception_handler(HTTPException)
    async def routing_failure(_: Request, error: HTTPException) -> JSONResponse:
        if error.status_code == 404:
            return _error(_not_found())
        return _error(
            Failure(
                error.status_code,
                "invalid_request",
                "The request could not be processed.",
            )
        )

    def authenticate(request: Request, *, mutation: bool = False) -> Session:
        identity = request.cookies.get(COOKIE, "")
        if not TOKEN.fullmatch(identity):
            raise _unauthenticated()
        with session_lock:
            session = current
        if (
            session is None
            or session.expires <= monotonic()
            or not compare_digest(session.identity, _digest(identity))
        ):
            raise _unauthenticated()
        if mutation:
            tokens = request.headers.getlist("x-csrf-token")
            if (
                len(tokens) != 1
                or not TOKEN.fullmatch(tokens[0])
                or not compare_digest(session.csrf, _digest(tokens[0]))
            ):
                raise _denied()
        return session

    def snapshot(run: str) -> dict[str, object]:
        if not UUID.fullmatch(run):
            raise _not_found()
        result = _store_call(store.get, run)
        if result is None:
            raise _not_found()
        return result

    def enqueue(key: str, rule: str | None) -> str:
        try:
            return store.enqueue(key, rule)
        except ValueError:
            raise Failure(
                409,
                "key_conflict",
                "This idempotency key was used for a different investigation.",
            ) from None

    @app.post("/v1/session")
    async def start_session(request: Request, response: Response) -> dict[str, str]:
        nonlocal current
        body = await _read_json(request, Login)
        if not compare_digest(_digest(body.password), owner_digest):
            raise _unauthenticated()
        identity, csrf = token_hex(32), token_hex(32)
        with session_lock:
            current = Session(
                _digest(identity), _digest(csrf), monotonic() + SESSION_SECONDS
            )
        response.set_cookie(
            COOKIE,
            identity,
            max_age=SESSION_SECONDS,
            path="/",
            secure=True,
            httponly=True,
            samesite="strict",
        )
        return {"csrf": csrf}

    @app.delete("/v1/session", status_code=204)
    async def end_session(request: Request) -> Response:
        nonlocal current
        authenticate(request, mutation=True)
        await _read_body(request, 0)
        session = authenticate(request, mutation=True)
        with session_lock:
            if current is session:
                current = None
        response = Response(status_code=204)
        response.delete_cookie(
            COOKIE, path="/", secure=True, httponly=True, samesite="strict"
        )
        return response

    @app.get("/v1/investigations")
    def recent(request: Request) -> dict[str, list[dict[str, object]]]:
        authenticate(request)
        return {"runs": _store_call(store.recent)}

    @app.post("/v1/investigations/{run}/decisions", status_code=201)
    async def decide(run: str, request: Request) -> dict[str, int]:
        authenticate(request, mutation=True)
        if not UUID.fullmatch(run):
            raise _not_found()
        body = await _read_json(request, Decision)
        authenticate(request, mutation=True)
        result = await run_in_threadpool(
            _store_call, store.decide, run, body.version, body.action, body.reason
        )
        if result is None:
            raise _not_found()
        if not result:
            raise Failure(
                409, "review_conflict", "Refresh this investigation before reviewing."
            )
        return {"version": body.version + 1}

    @app.post("/v1/investigations", status_code=202)
    async def create_investigation(request: Request) -> dict[str, str]:
        authenticate(request, mutation=True)
        keys = request.headers.getlist("idempotency-key")
        if len(keys) != 1 or not IDEMPOTENCY_KEY.fullmatch(keys[0]):
            raise _invalid()
        body = await _read_json(request, Investigation)
        authenticate(request, mutation=True)
        run = await run_in_threadpool(_store_call, enqueue, keys[0], body.rule)
        return {"id": run}

    @app.get("/v1/investigations/{run}")
    def get_investigation(run: str, request: Request) -> dict[str, object]:
        authenticate(request)
        return snapshot(run)

    @app.get("/v1/investigations/{run}/events")
    def get_events(run: str, request: Request) -> Response:
        authenticate(request)
        cursors = request.headers.getlist("last-event-id")
        after = 0
        if cursors:
            if len(cursors) != 1 or not EVENT_ID.fullmatch(cursors[0]):
                raise _invalid()
            after = int(cursors[0])
            if after > MAX_EVENT_ID:
                raise _invalid()
        state = snapshot(run)
        version = state["version"]
        assert isinstance(version, int)
        rows = _store_call(store.events, run, after)[:100]
        gap = any(
            row["seq"] != sequence for sequence, row in enumerate(rows, after + 1)
        )
        if after > version or gap or (after < version and not rows):
            if gap:
                state = snapshot(run)
                version = state["version"]
                assert isinstance(version, int)
            data = _event(version, "snapshot", state)
        else:
            data = "".join(
                _event(seq, "progress", row) for seq, row in enumerate(rows, after + 1)
            )
        return Response(data or ": up-to-date\n\n", media_type="text/event-stream")

    @app.get("/v1/investigations/{run}/artifacts/{key}")
    def get_report(run: str, key: str, request: Request) -> JSONResponse:
        authenticate(request)
        if key != "report":
            raise _not_found()
        report = snapshot(run)["report"]
        if report is None:
            raise _not_found()
        return JSONResponse(report)

    @app.post("/v1/investigations/{run}/cancel", status_code=202)
    async def cancel_investigation(run: str, request: Request) -> dict[str, str]:
        authenticate(request, mutation=True)
        if not UUID.fullmatch(run):
            raise _not_found()
        await _read_body(request, 0)
        authenticate(request, mutation=True)
        status = await run_in_threadpool(_store_call, store.cancel, run)
        if status is None:
            raise _not_found()
        return {"status": status}

    if intake is not None:
        service = intake

        def receive(operation: Callable[[], Receipt | None]) -> Response:
            try:
                result = operation()
            except IntakeError as exc:
                status = {
                    "invalid_signature": 403,
                    "inaccessible": 404,
                    "invalid_input": 422,
                    "conflict": 409,
                }[exc.code]
                raise Failure(status, exc.code, "Intake rejected.") from None
            if result is None:
                return Response(status_code=204)
            return JSONResponse(asdict(result), status_code=202)

        @app.post("/v1/hooks/github")
        async def hook(request: Request) -> Response:
            def header(name: str) -> str:
                values = request.headers.getlist(name)
                if len(values) != 1:
                    raise _invalid()
                return values[0]

            signature = header("x-hub-signature-256")
            delivery = header("x-github-delivery")
            event = header("x-github-event")
            raw = bytes(await _read_body(request, MAX_HOOK_BODY))
            return await run_in_threadpool(
                _store_call,
                receive,
                lambda: service.hook(
                    raw, signature=signature, delivery=delivery, event=event
                ),
            )

        @app.post("/v1/intake/{mode}")
        async def manual(mode: str, request: Request) -> Response:
            authenticate(request, mutation=True)
            if mode not in ("manual", "reconcile"):
                raise _not_found()
            body = await _read_json(request, Target)
            authenticate(request, mutation=True)
            fetch = service.reconcile if mode == "reconcile" else service.manual
            return await run_in_threadpool(
                _store_call, receive, lambda: fetch(body.repository, body.pr)
            )

    return app
