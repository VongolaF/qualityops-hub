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

load_header_value() {
  local env_file="$1"
  local key="$2"

  if [[ ! -f "$env_file" ]]; then
    printf '%s' ""
    return
  fi

  python3 - "$env_file" "$key" <<'PY'
import sys
from pathlib import Path

env_file = Path(sys.argv[1])
target_key = sys.argv[2]

for raw_line in env_file.read_text(encoding="utf-8").splitlines():
    line = raw_line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    if key.strip() != target_key:
        continue
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        value = value[1:-1]
    print(value)
    break
PY
}

detect_jmeter_bin() {
  local candidates=()
  local path_jmeter=""
  local p=""

  if command -v jmeter >/dev/null 2>&1; then
    path_jmeter="$(command -v jmeter)"
    candidates+=("$path_jmeter")
  fi

  candidates+=(
    "/opt/homebrew/bin/jmeter"
    "/usr/local/bin/jmeter"
    "/usr/bin/jmeter"
  )

  shopt -s nullglob
  for p in "$HOME"/apache-jmeter-*/bin/jmeter; do
    candidates+=("$p")
  done
  for p in /Applications/apache-jmeter-*/bin/jmeter; do
    candidates+=("$p")
  done
  shopt -u nullglob

  while IFS= read -r p; do
    [[ -n "$p" ]] && candidates+=("$p")
  done < <(find "$HOME/Documents" -type f -path '*/bin/jmeter' 2>/dev/null | head -n 20)

  local unique=()
  local seen="|"
  local c=""
  for c in "${candidates[@]}"; do
    if [[ -f "$c" && -x "$c" && "$seen" != *"|$c|"* ]]; then
      unique+=("$c")
      seen+="$c|"
    fi
  done

  if [[ ${#unique[@]} -eq 0 ]]; then
    printf '%s' ""
  else
    printf '%s' "${unique[0]}"
  fi
}

bash "$SCRIPT_DIR/precheck.sh" run "$ENV_FILE"
bash "$SCRIPT_DIR/init_perf_workspace.sh" "$ENV_FILE"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "[ERROR] Env file not found: $ENV_FILE"
  echo "Create it from: $SCRIPT_DIR/../inputs/run-config.txt"
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

INTERFACE_EXECUTION_MODE="${INTERFACE_EXECUTION_MODE:-concurrent}"
ROUNDS="${ROUNDS:-1}"

required_vars=(EXCEL_FILE CONCURRENCY SLEEP_SECONDS INTERFACE_EXECUTION_MODE ROUNDS)
for var in "${required_vars[@]}"; do
  if [[ -z "${!var:-}" ]]; then
    echo "[ERROR] Missing required variable: $var"
    exit 1
  fi
done

PERF_WORKSPACE_DIR="${PERF_WORKSPACE:-$SCRIPT_DIR/../performance-testing}"
if [[ "$PERF_WORKSPACE_DIR" != /* ]]; then
  PERF_WORKSPACE_DIR="$SKILL_ROOT/$PERF_WORKSPACE_DIR"
fi

if [[ -n "${REPORT_ROOT:-}" ]]; then
  REPORT_DIR="$(resolve_path "$REPORT_ROOT")"
else
  REPORT_DIR="$PERF_WORKSPACE_DIR/Report"
fi

RUN_ID="run_$(date +%Y%m%d_%H%M%S)"
RUN_DIR="$REPORT_DIR/History/$RUN_ID"
RUN_ERROR_DIR="$RUN_DIR/ErrorAnalysis"
ROOT_ERROR_DIR="$REPORT_DIR/ErrorAnalysis"

mkdir -p "$RUN_DIR" "$RUN_ERROR_DIR" "$ROOT_ERROR_DIR"

RUN_META_FILE="$RUN_DIR/压测前置信息.md"
cat > "$RUN_META_FILE" <<META
# 压测前置信息

- 生成时间: $(date '+%Y-%m-%d %H:%M:%S')
- 接口文档: ${EXCEL_FILE}
- 接口执行模式: ${INTERFACE_EXECUTION_MODE}
- 压测轮次: ${ROUNDS}
- 并发计划: ${CONCURRENCY}
- 轮次间隔(秒): ${SLEEP_SECONDS}
- 压测模式: ${TEST_MODE:-}
- 数据基线: ${BASELINE_DATA_DESC:-}
- 机器配置: ${MACHINE_SPEC:-}
META

echo "[INFO] Run directory: $RUN_DIR"
echo "[INFO] Run metadata file: $RUN_META_FILE"

PY_CMD="${PYTHON_BIN:-python3}"
EXCEL_PATH="$(resolve_path "$EXCEL_FILE")"
RUNNER_PATH="$(resolve_path "${PERF_RUNNER_SCRIPT:-}")"
JMETER_RUNTIME_BIN="${JMETER_BIN:-}"
HEADER_ENV_FILE="$PERF_WORKSPACE_DIR/Scripts/global-headers.env"
AUTH_TOKEN="$(load_header_value "$HEADER_ENV_FILE" "AUTHORIZATION")"

if [[ -z "$JMETER_RUNTIME_BIN" ]]; then
  JMETER_RUNTIME_BIN="$(detect_jmeter_bin)"
fi

if [[ -z "$RUNNER_PATH" ]]; then
  RUNNER_PATH="$SCRIPT_DIR/run_perf_with_history.py"
fi

if [[ -n "$JMETER_RUNTIME_BIN" ]]; then
  echo "[INFO] JMeter runtime binary: $JMETER_RUNTIME_BIN"
else
  echo "[WARN] JMeter binary is still empty. Configure JMETER_BIN if your runner requires explicit path."
fi

if [[ -n "$RUNNER_PATH" && -f "$RUNNER_PATH" ]]; then
  echo "[INFO] Executing bundled runner: $RUNNER_PATH"
  set +e
  if [[ -n "$AUTH_TOKEN" ]]; then
    set -- "$PY_CMD" "$RUNNER_PATH" \
      --excel "$EXCEL_PATH" \
      --jmeter-bin "$JMETER_RUNTIME_BIN" \
      --report-root "$REPORT_DIR" \
      --concurrency "$CONCURRENCY" \
      --sleep-seconds "$SLEEP_SECONDS" \
      --auth-token "$AUTH_TOKEN"
    "$@"
    rc=$?
  else
    "$PY_CMD" "$RUNNER_PATH" \
      --excel "$EXCEL_PATH" \
      --jmeter-bin "$JMETER_RUNTIME_BIN" \
      --report-root "$REPORT_DIR" \
      --concurrency "$CONCURRENCY" \
      --sleep-seconds "$SLEEP_SECONDS"
    rc=$?
  fi
  set -e
  if [[ $rc -ne 0 ]]; then
    echo "[ERROR] Runner failed with exit code: $rc"
    echo "Runner exit code: $rc" > "$RUN_ERROR_DIR/runner_exit_code.txt"
    cp "$RUN_ERROR_DIR/runner_exit_code.txt" "$ROOT_ERROR_DIR/${RUN_ID}_runner_exit_code.txt"
    exit $rc
  fi
  echo "[OK] Bundled runner finished successfully."
else
  echo "[ERROR] Bundled runner not found: $RUNNER_PATH"
  exit 1
fi

echo "[OK] Performance run workflow finished."
