from dataclasses import dataclass
from typing import Literal
from uuid import UUID

ErrorCode = Literal["invalid_signature", "invalid_input", "inaccessible", "conflict"]
Source = Literal["hook", "manual", "reconcile"]
MAX_ID = 2**63 - 1


class IntakeError(Exception):
    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Revision:
    repository: int
    installation: int
    pr: int
    base: str
    head: str
    revision: int


@dataclass(frozen=True, slots=True)
class Delivery:
    id: UUID
    digest: bytes


@dataclass(frozen=True, slots=True)
class Receipt(Revision):
    id: str
    source: Source
    out_of_order: bool
