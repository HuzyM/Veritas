import tomllib
from pathlib import Path


def test_locked_stack() -> None:
    names = {p["name"] for p in tomllib.loads(Path("uv.lock").read_text())["package"]}
    assert {
        "fastapi",
        "psycopg",
        "sqlalchemy",
        "alembic",
        "pytest",
        "ruff",
        "mypy",
        "coverage",
        "uvicorn",
        "httpx",
    } <= names
