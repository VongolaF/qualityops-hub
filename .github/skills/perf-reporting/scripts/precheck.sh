#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEFAULT_ENV_FILE="$SCRIPT_DIR/../inputs/run-config.local.txt"
MODE="${1:-run}"
ENV_FILE="${2:-$DEFAULT_ENV_FILE}"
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
    return
  fi

  if [[ ${#unique[@]} -gt 1 ]]; then
    echo "[WARN] Multiple JMeter candidates detected:" >&2
    for c in "${unique[@]}"; do
      echo "       - $c" >&2
    done
  fi

  printf '%s' "${unique[0]}"
}

print_install_guide() {
  local os_name
  local package_hint

  os_name="$(uname -s 2>/dev/null || echo Unknown)"
  case "$os_name" in
    Darwin|Linux)
      package_hint="apache-jmeter-xxxx.tgz"
      ;;
    MINGW*|MSYS*|CYGWIN*|Windows_NT)
      package_hint="apache-jmeter-xxxx.zip"
      ;;
    *)
      package_hint="macOS/Linux: apache-jmeter-xxxx.tgz; Windows: apache-jmeter-xxxx.zip"
      ;;
  esac

  echo "[GUIDE] Tool installation hints:"
  echo "[GUIDE] Official JMeter download: https://jmeter.apache.org/download_jmeter.cgi"
  echo "[GUIDE] Recommended package for current system ($os_name): $package_hint"
  echo "        - Install Homebrew: https://brew.sh"
  echo "        - Install Python:  brew install python"
  echo "        - Install JMeter:  brew install jmeter"
  echo "        - Verify Python:   python3 --version"
  echo "        - Verify JMeter:   jmeter -v"
}

if [[ "$MODE" != "run" && "$MODE" != "rebuild" ]]; then
  echo "[ERROR] Invalid mode: $MODE"
  echo "Usage: bash $SCRIPT_DIR/precheck.sh <run|rebuild> [env-file]"
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "[ERROR] Env file not found: $ENV_FILE"
  echo "Create it from: $SCRIPT_DIR/../inputs/run-config.txt"
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

# Backward-compatible defaults for older local config files.
INTERFACE_EXECUTION_MODE="${INTERFACE_EXECUTION_MODE:-concurrent}"
ROUNDS="${ROUNDS:-1}"

errors=()
warns=()
tool_error=false

add_error() {
  errors+=("$1")
}

add_warn() {
  warns+=("$1")
}

check_required_var() {
  local name="$1"
  if [[ -z "${!name:-}" ]]; then
    add_error "Missing required variable: $name"
  fi
}

check_file_exists() {
  local path="$1"
  local label="$2"
  if [[ ! -f "$path" ]]; then
    add_error "$label not found: $path"
  fi
}

check_dir_exists() {
  local path="$1"
  local label="$2"
  if [[ ! -d "$path" ]]; then
    add_error "$label not found: $path"
  fi
}

# Shared checks
PYTHON_CMD="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_CMD" >/dev/null 2>&1; then
  add_error "Python runtime not found: $PYTHON_CMD"
  tool_error=true
else
  echo "[INFO] Python runtime: $($PYTHON_CMD --version 2>&1 | head -n 1)"
fi

PERF_WORKSPACE_VAL="${PERF_WORKSPACE:-$SCRIPT_DIR/../performance-testing}"
if [[ "$PERF_WORKSPACE_VAL" != /* ]]; then
  PERF_WORKSPACE_VAL="$SKILL_ROOT/$PERF_WORKSPACE_VAL"
fi

if [[ "$MODE" == "run" ]]; then
  check_required_var EXCEL_FILE
  check_required_var CONCURRENCY
  check_required_var SLEEP_SECONDS
fi

if [[ ${#errors[@]} -eq 0 ]]; then
  if [[ "$MODE" == "run" ]]; then
    if [[ -n "${EXCEL_FILE:-}" ]]; then
      EXCEL_PATH="$(resolve_path "$EXCEL_FILE")"
      check_file_exists "$EXCEL_PATH" "Excel file"
    fi

    if [[ -n "${JMETER_BIN:-}" ]]; then
      if [[ ! -f "$JMETER_BIN" ]]; then
        add_error "JMeter binary not found: $JMETER_BIN"
      elif [[ ! -x "$JMETER_BIN" ]]; then
        add_error "JMeter binary is not executable: $JMETER_BIN"
      else
        JMETER_RUNTIME_BIN="$JMETER_BIN"
        echo "[INFO] JMeter binary from JMETER_BIN: $JMETER_RUNTIME_BIN"
      fi
    else
      JMETER_RUNTIME_BIN="$(detect_jmeter_bin)"
      if [[ -n "$JMETER_RUNTIME_BIN" ]]; then
        echo "[INFO] Auto-detected JMeter binary: $JMETER_RUNTIME_BIN"
      else
        add_error "JMeter not found. Set JMETER_BIN, install jmeter to PATH, or download it from the official site."
        tool_error=true
      fi
    fi

    if [[ -n "${REPORT_ROOT:-}" ]]; then
      REPORT_PATH="$(resolve_path "$REPORT_ROOT")"
    else
      REPORT_PATH="$PERF_WORKSPACE_VAL/Report"
    fi
    REPORT_PARENT="$(dirname "$REPORT_PATH")"
    if [[ ! -d "$REPORT_PARENT" ]]; then
      add_warn "Report parent directory does not exist yet: $REPORT_PARENT"
    fi

    if [[ -n "${SLEEP_SECONDS:-}" && ! "${SLEEP_SECONDS}" =~ ^[0-9]+$ ]]; then
      add_error "SLEEP_SECONDS must be a non-negative integer: ${SLEEP_SECONDS}"
    fi

    if [[ -n "${CONCURRENCY:-}" ]]; then
      if [[ ! "${CONCURRENCY}" =~ ^[0-9]+(,[0-9]+)*$ ]]; then
        add_error "CONCURRENCY format invalid: ${CONCURRENCY} (expected: 10,50,100)"
      fi
    fi

    if [[ -n "${ROUNDS:-}" && ! "${ROUNDS}" =~ ^[0-9]+$ ]]; then
      add_error "ROUNDS must be a positive integer: ${ROUNDS}"
    fi

    if [[ -n "${INTERFACE_EXECUTION_MODE:-}" ]]; then
      case "${INTERFACE_EXECUTION_MODE}" in
        single|concurrent)
          ;;
        *)
          add_error "INTERFACE_EXECUTION_MODE must be single or concurrent"
          ;;
      esac
    fi

    if [[ -z "${BASELINE_DATA_DESC:-}" ]]; then
      add_warn "BASELINE_DATA_DESC is empty. It is recommended for final summary."
    fi

    if [[ -z "${MACHINE_SPEC:-}" ]]; then
      add_warn "MACHINE_SPEC is empty. It is recommended for final summary."
    fi
  fi

  if [[ "$MODE" == "rebuild" ]]; then
    if [[ -n "${REPORT_ROOT:-}" ]]; then
      REPORT_PATH="$(resolve_path "$REPORT_ROOT")"
    else
      REPORT_PATH="$PERF_WORKSPACE_VAL/Report"
    fi
    check_dir_exists "$REPORT_PATH" "Report directory"
    check_dir_exists "$REPORT_PATH/History" "Report history directory"
  fi
fi

if [[ ${#warns[@]} -gt 0 ]]; then
  for w in "${warns[@]}"; do
    echo "[WARN] $w"
  done
fi

if [[ ${#errors[@]} -gt 0 ]]; then
  for e in "${errors[@]}"; do
    echo "[ERROR] $e"
  done
  if [[ "$tool_error" == true ]]; then
    print_install_guide
  fi
  echo "[HINT] Fix the errors above, then rerun."
  exit 1
fi

if [[ "$MODE" == "run" && ${#errors[@]} -eq 0 && -n "${JMETER_RUNTIME_BIN:-}" ]]; then
  echo "[INFO] Effective JMeter binary: $JMETER_RUNTIME_BIN"
fi

echo "[OK] Precheck passed for mode: $MODE"
