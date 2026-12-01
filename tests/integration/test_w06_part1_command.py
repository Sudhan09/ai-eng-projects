import tomllib
from pathlib import Path

import pytest

import aiofetch
from aiofetch.__main__ import run

pytestmark = pytest.mark.integration
PROJECT = Path(aiofetch.__file__).parents[2]
PYPROJECT = tomllib.loads((PROJECT / "pyproject.toml").read_text())["project"]


def test_the_command_prints_the_version(monkeypatch, capsys):
    assert PYPROJECT["scripts"] == {"aiofetch": "aiofetch.__main__:run"}
    monkeypatch.setattr("sys.argv", ["aiofetch", "--version"])
    with pytest.raises(SystemExit) as stopped:
        run()
    assert stopped.value.code == 0 and capsys.readouterr().out == "aiofetch 1.0.0\n"
