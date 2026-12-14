"""Reviewed pytest entry point for the fixed shipping fixture."""

import importlib
import json
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent
sys.path.insert(0, str(WORKSPACE))
sys.path.insert(0, str(WORKSPACE.parent / "dependencies"))

import pytest
from coverage import Coverage

INPUTS, EXPECTED = json.loads((WORKSPACE / "inputs.json").read_text(encoding="ascii"))
observations = {}


@pytest.mark.parametrize("index,cents", list(enumerate(INPUTS)))
def test_free_delivery(index, cents):
    from snapshot import free_delivery

    value = free_delivery(cents)
    assert type(value) is bool
    observations[index] = value
    if EXPECTED is not None:
        assert value == EXPECTED[index]


if __name__ == "__main__":
    coverage = Coverage(
        config_file=False,
        timid=True,
        data_file=None,
        include=[str(WORKSPACE / "snapshot.py")],
    )
    coverage.start()
    module = importlib.import_module("test_fixture")
    exit_code = pytest.main(
        [
            "-c",
            str(WORKSPACE / "pytest.ini"),
            "-p",
            "no:cacheprovider",
            "--disable-plugin-autoload",
            "--noconftest",
            "--assert=plain",
            "--capture=sys",
            "-q",
            str(WORKSPACE / "test_fixture.py"),
        ],
    )
    coverage.stop()
    executed = coverage.get_data().lines(str(WORKSPACE / "snapshot.py"))
    values = [module.observations[index] for index in sorted(module.observations)]
    (WORKSPACE / "result.json").write_text(
        json.dumps({"values": values, "executed": executed}), encoding="ascii"
    )
    raise SystemExit(exit_code)
