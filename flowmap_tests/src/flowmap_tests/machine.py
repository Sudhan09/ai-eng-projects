"""What differs between Linux and Windows, in one place: UTF-8, the file lock, a project's Python, Chrome."""

import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

try:
    import fcntl
except ImportError:
    import msvcrt

WINDOWS = os.name == "nt"
if WINDOWS:  # its Python reads and prints cp1252 unless told: the children by this setting, our own output here
    os.environ["PYTHONUTF8"] = "1"
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def posix(path):
    """A path with / on both, so saved data and shell scripts read the same."""
    return path.replace(os.sep, "/")


# the Python a git hook calls (Git for Windows has no python3: the one running this)
PYTHON = shlex.quote(posix(sys.executable)) if WINDOWS else "python3"


def lock(f, wait=True):
    """Lock an open file until it is closed. wait=False: BlockingIOError when someone else holds it."""
    if not WINDOWS:
        return fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
    while True:
        try:
            return msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            if not wait:
                raise BlockingIOError(f"{f.name} is locked") from None
            time.sleep(0.1)


def project_python(c):
    """The Python of a week's project (c: its settings): PYTHON when set, else its repo's .venv."""
    return c.get("PYTHON") or os.path.join(c["REPO"], ".venv", *(("Scripts", "python.exe") if WINDOWS else ("bin", "python")))


def chrome():
    """Chrome's program, or None."""
    places = [os.path.join(os.environ.get(v, ""), "Google", "Chrome", "Application", "chrome.exe")
              for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")] if WINDOWS else []
    return shutil.which("google-chrome") or next((p for p in places if os.path.exists(p)), None)


def dump_dom(page, seconds):
    """A local page's HTML once its scripts have run in headless Chrome; "" without Chrome or past the time."""
    profile = tempfile.mkdtemp(prefix="flowmap-chrome-")  # its own, so a Chrome you have open is never touched
    try:
        return subprocess.run([chrome() or "google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1440,900",
                               f"--user-data-dir={profile}", "--virtual-time-budget=2500000", "--dump-dom", pathlib.Path(page).resolve().as_uri()],
                              capture_output=True, encoding="utf-8", timeout=seconds).stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    finally:
        shutil.rmtree(profile, ignore_errors=True)
