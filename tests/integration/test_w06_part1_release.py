import ast
import re
import sys
import tomllib
from pathlib import Path

import pytest

import aiofetch

pytestmark = pytest.mark.integration
PROJECT = Path(aiofetch.__file__).parents[2]

PYPROJECT = tomllib.loads((PROJECT / "pyproject.toml").read_text())["project"]
IMPORT_NAMES = {"pydantic_settings": "pydantic-settings", "opentelemetry": "opentelemetry-api"}


def declared(requirements):
    """The distribution names in a list of requirement strings, normalised."""
    return {
        re.split(r"[<>=!~\[; ]", r, maxsplit=1)[0].lower().replace("_", "-") for r in requirements
    }


def third_party_imports(path):
    """The top-level names a module imports that are neither stdlib nor aiofetch."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return {n for n in names if n not in sys.stdlib_module_names and n != "aiofetch"}


def test_the_version_lives_in_one_place():
    assert PYPROJECT["dynamic"] == ["version"] and aiofetch.__version__ == "1.0.0"


def test_every_import_is_a_declared_dependency():
    core = declared(PYPROJECT["dependencies"])
    extras = {name: declared(reqs) for name, reqs in PYPROJECT["optional-dependencies"].items()}
    undeclared = []
    for path in sorted((PROJECT / "src" / "aiofetch").glob("*.py")):
        for name in third_party_imports(path):
            dist = IMPORT_NAMES.get(name, name).lower().replace("_", "-")
            if dist not in core and not any(dist in reqs for reqs in extras.values()):
                undeclared.append(f"{path.name}: {name}")
    assert undeclared == []
