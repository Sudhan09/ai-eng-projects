#!/usr/bin/env bash
# Rebuild the project map (build/flowmap.html). Same as: flowmap.py build [--check]
here=$(dirname "$0") python=$(dirname "$0")/../.venv/Scripts/python.exe  # the workspace's Python on Windows
[ -x "$python" ] || python=python3
exec "$python" "$here/src/flowmap_tests/flowmap.py" build "$@"
