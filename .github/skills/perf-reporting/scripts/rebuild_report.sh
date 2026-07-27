#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEFAULT_ENV_FILE="$SCRIPT_DIR/../inputs/run-config.local.txt"
ENV_FILE="${1:-$DEFAULT_ENV_FILE}"
SKILL_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

resolve_path() {
  local raw="$1"
  if [[ -z "$raw" ]]; then
    printf '%s' ""
    return
  fi
  if [[ "$raw" == /* ]]; then
    printf '%s' "$raw"
  else
    printf '%s' "$SKILL_ROOT/$raw"
  fi
}

bash "$SCRIPT_DIR/precheck.sh" rebuild "$ENV_FILE"
bash "$SCRIPT_DIR/init_perf_workspace.sh" "$ENV_FILE"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "[ERROR] Env file not found: $ENV_FILE"
  echo "Create it from: $SCRIPT_DIR/../inputs/run-config.txt"
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

PERF_WORKSPACE_DIR="${PERF_WORKSPACE:-$SCRIPT_DIR/../performance-testing}"
if [[ "$PERF_WORKSPACE_DIR" != /* ]]; then
  PERF_WORKSPACE_DIR="$SKILL_ROOT/$PERF_WORKSPACE_DIR"
fi

if [[ -n "${REPORT_ROOT:-}" ]]; then
  REPORT_DIR="$(resolve_path "$REPORT_ROOT")"
else
  REPORT_DIR="$PERF_WORKSPACE_DIR/Report"
fi

REBUILD_SCRIPT="$(resolve_path "${PERF_REBUILD_SCRIPT:-}")"
PY_CMD="${PYTHON_BIN:-python3}"

if [[ -z "$REBUILD_SCRIPT" ]]; then
  REBUILD_SCRIPT="$SCRIPT_DIR/rebuild_from_run.py"
fi

if [[ -n "$REBUILD_SCRIPT" && -f "$REBUILD_SCRIPT" ]]; then
  "$PY_CMD" "$REBUILD_SCRIPT" --report-root "$REPORT_DIR"
  echo "[OK] Rebuild script finished."
else
  echo "[ERROR] Rebuild script not found: $REBUILD_SCRIPT"
  exit 1
fi

echo "[OK] Report rebuild finished."
