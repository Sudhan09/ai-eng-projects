"""Build the wheel and sdist, check them, and install the wheel where nothing else is."""

import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL = {"aiofetch.storage", "aiofetch.embed"}  # they need the [ml] extra
PROBE = """\
import importlib, sys
for name in sys.argv[1:]:
    try:
        importlib.import_module(name)
    except ImportError:
        print(name)
"""


def sh(*args: str | Path) -> str:
    """Run one command; its output, or a CalledProcessError if it failed."""
    done = subprocess.run(
        [str(a) for a in args], cwd=ROOT, capture_output=True, text=True, check=True, timeout=300
    )
    return done.stdout + done.stderr


def failing_imports(python: Path, modules: list[str]) -> list[str]:
    return sh(python, "-c", PROBE, *modules).split()


def main() -> int:
    for old in [*ROOT.glob("dist/*.whl"), *ROOT.glob("dist/*.tar.gz")]:
        old.unlink()
    sh("uv", "build", "--quiet", "--out-dir", ROOT / "dist")  # here, even in a workspace
    wheel, sdist = next(ROOT.glob("dist/*.whl")), next(ROOT.glob("dist/*.tar.gz"))
    print("built:", wheel.name, sdist.name)
    passed = sh(sys.executable, "-m", "twine", "check", wheel, sdist).count("PASSED")
    print(f"twine check: {passed} of 2 PASSED")
    names = zipfile.ZipFile(wheel).namelist()
    modules = sorted(
        name.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
        for name in names
        if name.startswith("aiofetch/") and name.endswith(".py")
    )
    typed = "aiofetch/py.typed" in names
    print(f"wheel: {wheel.stat().st_size / 1024:.0f} KiB, py.typed shipped: {typed}")
    with tempfile.TemporaryDirectory() as venv:
        python = Path(venv) / "bin" / "python"
        sh("uv", "venv", "--quiet", "--python", sys.executable, venv)
        sh("uv", "pip", "install", "--quiet", "--python", python, wheel)
        failed = failing_imports(python, modules)
        print(
            f"fresh install: {len(modules) - len(failed)} of {len(modules)} modules import;",
            "failing:",
            ", ".join(failed) or "none",
        )
        sh("uv", "pip", "install", "--quiet", "--python", python, f"{wheel}[ml]")
        failed_ml = failing_imports(python, modules)
        print(f"with [ml]: {len(modules) - len(failed_ml)} of {len(modules)} modules import")
        print("console script:", sh(Path(venv) / "bin" / "aiofetch", "--version").strip())
    ok = passed == 2 and typed and set(failed) <= OPTIONAL and not failed_ml
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

