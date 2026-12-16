#!/bin/sh
# Only for the old Linux setup; on Windows, run flowmap.py itself.
# For Claude's remote shell (device_bash): run a command as if on Hari's machine.
# The remote shell mounts Hari's folders under $HOME/mnt/<name> and only has an old Python.
# This maps them back to their real /home/sudhan/... paths (a private mount namespace, nothing
# changes on disk) and puts Hari's own uv Python 3.14 first on PATH, so .venv links, git hooks
# and flowmap's absolute paths all work.
# Needs these folders connected: ai_eng_workspace, ai_eng_canonical, and ~/.local/share/uv/python.
# GIT_HTTP_PROXY_AUTHMETHOD: the sandbox proxy needs basic auth, and pre-commit drops GIT_CONFIG_PARAMETERS
# (where the sandbox sets it), so it is passed the way pre-commit keeps.
# Usage: sh tools/remote_shell.sh <dir under /home/sudhan> <command...>
#   sh tools/remote_shell.sh /home/sudhan/ai_eng_workspace/flowmap_tests python3 src/flowmap_tests/flowmap.py update
MNT="${MNT:-$HOME/mnt}"
export MNT
exec unshare -Urm sh -c '
mount -t tmpfs none /home
for d in ai_eng_workspace ai_eng_canonical leetcode_claude concept_shorts; do
  [ -d "$MNT/$d" ] && mkdir -p /home/sudhan/$d && mount --bind "$MNT/$d" /home/sudhan/$d
done
mkdir -p /home/sudhan/.local/share/uv/python && mount --bind "$MNT/python" /home/sudhan/.local/share/uv/python
export HOME=/home/sudhan PATH=/home/sudhan/.local/share/uv/python/cpython-3.14-linux-x86_64-gnu/bin:$PATH
export GIT_HTTP_PROXY_AUTHMETHOD=basic TMPDIR=/tmp TAR_OPTIONS="--no-same-owner --no-same-permissions" GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="*"
cd "$1"; shift; exec "$@"' sh "$@"
