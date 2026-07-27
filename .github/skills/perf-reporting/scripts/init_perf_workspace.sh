#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEFAULT_ENV_FILE="$SCRIPT_DIR/../inputs/run-config.local.txt"
ENV_FILE="${1:-$DEFAULT_ENV_FILE}"
SKILL_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ -f "$ENV_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$ENV_FILE"
fi

PERF_WORKSPACE_DIR="${PERF_WORKSPACE:-$SCRIPT_DIR/../performance-testing}"
if [[ "$PERF_WORKSPACE_DIR" != /* ]]; then
  PERF_WORKSPACE_DIR="$SKILL_ROOT/$PERF_WORKSPACE_DIR"
fi

REPORT_DIR="$PERF_WORKSPACE_DIR/Report"
HISTORY_DIR="$REPORT_DIR/History"
ROOT_ERROR_DIR="$REPORT_DIR/ErrorAnalysis"
SCRIPTS_DIR="$PERF_WORKSPACE_DIR/Scripts"

mkdir -p "$HISTORY_DIR" "$ROOT_ERROR_DIR" "$SCRIPTS_DIR"

if [[ ! -f "$REPORT_DIR/latest-performance-report.html" ]]; then
  cat > "$REPORT_DIR/latest-performance-report.html" <<'HTML'
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Latest Performance Report</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 32px; line-height: 1.6; }
    .card { border: 1px solid #d9d9d9; border-radius: 8px; padding: 16px; max-width: 840px; }
  </style>
</head>
<body>
  <h1>Latest Performance Report</h1>
  <div class="card">
    <p>This placeholder is overwritten by the report generation script after a performance run.</p>
    <p>Keep this stable filename so the latest result can be shared directly.</p>
  </div>
</body>
</html>
HTML
fi

if [[ ! -f "$SCRIPTS_DIR/global-headers-template.txt" ]]; then
  cat > "$SCRIPTS_DIR/global-headers-template.txt" <<'ENV'
# Copy to global-headers.env and update values locally.
# Do not commit real secrets.

AUTHORIZATION=Bearer <replace_token>
CONTENT_TYPE=application/json
ACCEPT=application/json
X_TENANT_ID=<optional>
X_TRACE_ID=<optional>
ENV
fi

if [[ ! -f "$SCRIPTS_DIR/global-headers.env" ]]; then
  cp "$SCRIPTS_DIR/global-headers-template.txt" "$SCRIPTS_DIR/global-headers.env"
fi

if [[ ! -f "$SCRIPTS_DIR/run-summary-template.md" ]]; then
  cat > "$SCRIPTS_DIR/run-summary-template.md" <<'MD'
# 压测总结模板

## 基本信息
- 压测时间:
- 压测人:
- 压测目标:
- 压测模式:

## 环境与数据
- 机器配置:
- 数据基线:
- 接口执行模式(并发/单独):
- 轮次与并发:

## 结果摘要
- 成功率:
- 平均响应时间:
- P95:
- P99:
- TPS:

## 风险与结论
- 主要瓶颈:
- 失败类型:
- 优化建议:
MD
fi

echo "[OK] Performance workspace ready: $PERF_WORKSPACE_DIR"
echo "[INFO] Report dir: $REPORT_DIR"
echo "[INFO] History dir: $HISTORY_DIR"
echo "[INFO] Global headers file: $SCRIPTS_DIR/global-headers.env"
