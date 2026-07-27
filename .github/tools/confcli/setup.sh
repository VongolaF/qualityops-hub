#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_BIN="${PYTHON_BIN:-python3}"

fail() {
  echo "confcli setup failed: $1" >&2
  exit 1
}

command -v "$PYTHON_BIN" >/dev/null 2>&1 || fail "python executable '$PYTHON_BIN' was not found"

"$PYTHON_BIN" -m venv "$VENV_DIR" || fail "unable to create virtual environment at $VENV_DIR"
if ! "$VENV_DIR/bin/python" -m pip --version >/dev/null 2>&1; then
  "$VENV_DIR/bin/python" -m ensurepip --upgrade || fail "ensurepip failed while bootstrapping pip in $VENV_DIR"
fi
"$VENV_DIR/bin/python" -m pip install --upgrade pip || fail "pip upgrade failed; check Python packaging support and package index access"
"$VENV_DIR/bin/python" -m pip install -e "$SCRIPT_DIR" || fail "editable install failed; verify network/package index access and local package metadata"

cat <<EOF
confcli installed in: $VENV_DIR
Run with:
  $VENV_DIR/bin/confcli --help
EOF