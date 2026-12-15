"""Decode the bounded, simulated pull request envelope."""

import hashlib
import hmac
import json
import re
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.github.model import MAX_ID, Delivery, IntakeError, Revision

MAX_HOOK_BODY = 16_384
MAX_DEPTH = 8
SIGNATURE = re.compile(r"sha256=[0-9a-f]{64}")
DELIVERY_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
EVENT = re.compile(r"[a-z][a-z0-9_]{0,39}")
ACTIONS = {"opened", "reopened", "synchronize"}
PositiveID = Annotated[int, Field(gt=0, le=MAX_ID)]
GitSHA = Annotated[str, Field(min_length=40, max_length=40, pattern=r"^[0-9a-f]{40}$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Identity(StrictModel):
    id: PositiveID


class Ref(StrictModel):
    sha: GitSHA

    @field_validator("sha")
    @classmethod
    def object_id(cls, value: str) -> str:
        if value == "0" * 40:
            raise ValueError("zero object id")
        return value


class PullRequest(StrictModel):
    base: Ref
    head: Ref


class Envelope(StrictModel):
    action: str
    installation: Identity
    repository: Identity
    number: PositiveID
    pull_request: PullRequest
    revision: PositiveID


def _unique_object(entries: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for key, value in entries:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj


def _reject_constant(_: str) -> None:
    raise ValueError("invalid constant")


def _limit_depth(body: str) -> None:
    depth = 0
    quoted = False
    escaped = False
    for char in body:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "{[":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("nested too deeply")
        elif char in "}]":
            depth -= 1
            if depth < 0:
                raise ValueError("invalid nesting")


def decode_hook(
    raw: bytes, secret: bytes, signature: str, delivery: str, event: str
) -> tuple[Revision, Delivery] | None:
    if len(raw) > MAX_HOOK_BODY:
        raise IntakeError("invalid_input")
    if not SIGNATURE.fullmatch(signature) or not hmac.compare_digest(
        signature[7:], hmac.new(secret, raw, hashlib.sha256).hexdigest()
    ):
        raise IntakeError("invalid_signature")
    if not DELIVERY_ID.fullmatch(delivery) or not EVENT.fullmatch(event):
        raise IntakeError("invalid_input")
    if event != "pull_request":
        return None
    try:
        body = raw.decode("utf-8")
        _limit_depth(body)
        data = json.loads(
            body, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
        if not isinstance(data, dict):
            raise TypeError("invalid object")
        action = data.get("action")
        if not isinstance(action, str) or not EVENT.fullmatch(action):
            raise ValueError("invalid action")
        if action not in ACTIONS:
            return None
        parsed = Envelope.model_validate(data)
    except (TypeError, ValueError):
        raise IntakeError("invalid_input") from None
    revision = Revision(
        repository=parsed.repository.id,
        installation=parsed.installation.id,
        pr=parsed.number,
        base=parsed.pull_request.base.sha,
        head=parsed.pull_request.head.sha,
        revision=parsed.revision,
    )
    return revision, Delivery(UUID(delivery), hashlib.sha256(raw).digest())
