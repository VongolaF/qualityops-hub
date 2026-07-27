#!/usr/bin/env python3
"""Run multiple concurrency scenarios and generate merged latest reports."""

from __future__ import annotations

import argparse
import html
import json
import ssl
import subprocess
import sys
import time
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run performance tests with run history output")
    parser.add_argument("--excel", required=True, help="Excel/CSV input path")
    parser.add_argument("--jmeter-bin", required=True, help="JMeter executable path")
    parser.add_argument("--report-root", required=True, help="Report root directory")
    parser.add_argument("--concurrency", default="10,50,100,200", help="Comma-separated concurrency list")
    parser.add_argument("--sleep-seconds", type=int, default=5, help="Pause between concurrency levels")
    parser.add_argument("--runner-script", help="Optional override for single-run runner script")
    parser.add_argument("--auth-token", default="", help="Authorization token for preflight and JMeter")
    return parser.parse_args()


def load_builder_module(script_path: Path):
    spec = spec_from_file_location("build_and_run_from_excel", script_path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_first_endpoint(input_path: Path) -> dict[str, str]:
    builder = load_builder_module(Path(__file__).resolve().parent / "build_and_run_from_excel.py")
    endpoint = builder.load_endpoints(input_path)[0]
    return {
        "name": endpoint.name,
        "url": endpoint.url,
        "method": endpoint.method,
        "body": endpoint.body,
    }


def is_auth_failure(http_status: int, payload: dict[str, object] | None, raw_text: str) -> tuple[bool, str]:
    message = ""
    code = None
    if payload and isinstance(payload, dict):
        code = payload.get("code")
        payload_message = payload.get("message")
        if isinstance(payload_message, str):
            message = payload_message
    text = (message or raw_text or "").lower()
    matched_message = (
        "current user not login" in text
        or "invalid session" in text
        or "no access permission" in text
    )
    matched_code = str(code) in {"401", "403"}
    matched_status = http_status in {401, 403}
    if matched_message or matched_code or matched_status:
        return True, f"http={http_status}, code={code}, message={message or raw_text[:200]}"
    return False, ""


def preflight_auth_check(input_path: Path, auth_token: str) -> None:
    if not auth_token:
        return

    endpoint = load_first_endpoint(input_path)
    request_data = endpoint["body"].encode("utf-8") if endpoint["method"] in {"POST", "PUT", "PATCH", "DELETE"} and endpoint["body"] else None
    request = Request(endpoint["url"], data=request_data, method=endpoint["method"])
    request.add_header("Content-Type", "application/json;charset=UTF-8")
    request.add_header("Authorization", auth_token)
    request.add_header("User-Agent", "Perf-Preflight")

    status = 0
    raw_text = ""
    payload = None
    try:
        insecure_context = ssl._create_unverified_context()
        with urlopen(request, timeout=30, context=insecure_context) as response:
            status = getattr(response, "status", 200) or 200
            raw_text = response.read().decode("utf-8", errors="ignore")
    except HTTPError as exc:
        status = exc.code
        raw_text = exc.read().decode("utf-8", errors="ignore") if exc.fp else str(exc)
    except URLError as exc:
        raise RuntimeError(f"Preflight request failed: {exc}") from exc

    try:
        if raw_text:
            payload = json.loads(raw_text)
    except Exception:
        payload = None

    auth_failed, detail = is_auth_failure(status, payload, raw_text)
    if auth_failed:
        raise RuntimeError(
            "Authentication failed during preflight check. "
            f"Endpoint={endpoint['name']} {endpoint['url']}, detail={detail}"
        )


def interface_group_key(label: str) -> str:
    if "_C" in label:
        return label.rsplit("_C", 1)[0]
    return label


def error_rate_value(text: object) -> float:
    try:
        return float(str(text).replace("%", "").strip())
    except ValueError:
        return 0.0


def summarize_jtl(jtl_path: Path):
    builder = load_builder_module(Path(__file__).resolve().parent / "build_and_run_from_excel.py")
    return builder.summarize_jtl(jtl_path)


def build_latest_html(run_dir: Path, overviews: list[dict[str, object]], details: list[dict[str, object]], error_rows: list[dict[str, object]]) -> str:
    concurrency_rows = []
    for row in overviews:
        concurrency_rows.append(
            "<tr>"
            f"<td>C{row['并发']}</td>"
            f"<td>{row['总请求数']}</td>"
            f"<td>{row['错误数']}</td>"
            f"<td>{html.escape(str(row['错误率']))}</td>"
            f"<td>{html.escape(str(row['平均响应(ms)']))}</td>"
            f"<td>{row['P90(ms)']}</td>"
            f"<td>{row['P95(ms)']}</td>"
            f"<td>{html.escape(str(row['吞吐量(req/s)']))}</td>"
            "</tr>"
        )

    detail_rows = []
    for row in details:
        detail_rows.append(
            "<tr>"
            f"<td>{html.escape(str(row['接口标签']))}</td>"
            f"<td>C{row['并发']}</td>"
            f"<td>{row['采样数']}</td>"
            f"<td>{row['错误数']}</td>"
            f"<td>{html.escape(str(row['错误率']))}</td>"
            f"<td>{html.escape(str(row['平均响应(ms)']))}</td>"
            f"<td>{row['P90(ms)']}</td>"
            f"<td>{row['P95(ms)']}</td>"
            f"<td>{html.escape(str(row['吞吐量(req/s)']))}</td>"
            "</tr>"
        )

    error_section = ""
    if error_rows:
        items = []
        for row in error_rows[:100]:
            items.append(
                "<tr>"
                f"<td>{html.escape(str(row['接口标签']))}</td>"
                f"<td>{html.escape(str(row['错误码']))}</td>"
                f"<td>{html.escape(str(row['错误信息']))}</td>"
                f"<td>{row['次数']}</td>"
                "</tr>"
            )
        error_section = (
            "<h2>错误分析</h2>"
            "<table><thead><tr><th>接口标签</th><th>错误码</th><th>错误信息</th><th>次数</th></tr></thead>"
            f"<tbody>{''.join(items)}</tbody></table>"
        )

    total_requests = sum(int(row["总请求数"]) for row in overviews)
    total_errors = sum(int(row["错误数"]) for row in overviews)
    total_error_rate = (total_errors / total_requests * 100) if total_requests else 0.0
    avg_rt = 0.0
    if overviews:
        avg_rt = sum(float(str(row["平均响应(ms)"])) for row in overviews) / len(overviews)

    return f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
    <title>Latest Performance Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 24px; color: #111827; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px; }}
    .card {{ border: 1px solid #d1d5db; border-radius: 10px; padding: 14px; background: #f9fafb; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; font-size: 14px; }}
    th, td {{ border: 1px solid #e5e7eb; padding: 8px; text-align: left; }}
    th {{ background: #f3f4f6; }}
    .muted {{ color: #6b7280; }}
  </style>
</head>
<body>
    <h1>Latest Performance Report</h1>
  <p class=\"muted\">归档目录：{html.escape(str(run_dir))}</p>
  <div class=\"grid\">
    <div class=\"card\"><strong>总请求数</strong><div>{total_requests}</div></div>
    <div class=\"card\"><strong>总错误数</strong><div>{total_errors}</div></div>
    <div class=\"card\"><strong>综合错误率</strong><div>{total_error_rate:.2f}%</div></div>
    <div class=\"card\"><strong>平均响应(ms)</strong><div>{avg_rt:.2f}</div></div>
  </div>
  <h2>并发级别总览</h2>
  <table>
    <thead><tr><th>并发</th><th>总请求数</th><th>错误数</th><th>错误率</th><th>平均响应(ms)</th><th>P90(ms)</th><th>P95(ms)</th><th>吞吐量(req/s)</th></tr></thead>
    <tbody>{''.join(concurrency_rows)}</tbody>
  </table>
  <h2>接口明细</h2>
  <table>
    <thead><tr><th>接口标签</th><th>并发</th><th>采样数</th><th>错误数</th><th>错误率</th><th>平均响应(ms)</th><th>P90(ms)</th><th>P95(ms)</th><th>吞吐量(req/s)</th></tr></thead>
    <tbody>{''.join(detail_rows)}</tbody>
  </table>
  {error_section}
</body>
</html>
"""


def write_combined_outputs(report_root: Path, run_dir: Path, overviews: list[dict[str, object]], details: list[dict[str, object]], error_rows: list[dict[str, object]]) -> None:
    latest_html = report_root / "latest-performance-report.html"
    archived_latest_html = run_dir / "latest-performance-report.html"
    html_doc = build_latest_html(run_dir, overviews, details, error_rows)
    latest_html.write_text(html_doc, encoding="utf-8")
    archived_latest_html.write_text(html_doc, encoding="utf-8")

    merged_md = run_dir / "压测结果汇总_合并.md"
    lines = [
        "# 压测结果汇总（合并）",
        "",
        "| 并发 | 总请求数 | 错误数 | 错误率 | 平均响应(ms) | P90(ms) | P95(ms) | 吞吐量(req/s) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in overviews:
        lines.append(
            f"| {row['并发']} | {row['总请求数']} | {row['错误数']} | {row['错误率']} | {row['平均响应(ms)']} | {row['P90(ms)']} | {row['P95(ms)']} | {row['吞吐量(req/s)']} |"
        )
    lines.append("")
    merged_md.write_text("\n".join(lines), encoding="utf-8")

    if error_rows:
        error_md = run_dir / "错误分析_合并.md"
        error_lines = [
            "# 错误分析（合并）",
            "",
            "| 接口标签 | 错误码 | 错误信息 | 次数 |",
            "|---|---|---|---:|",
        ]
        for row in error_rows:
            error_lines.append(f"| {row['接口标签']} | {row['错误码']} | {row['错误信息']} | {row['次数']} |")
        error_lines.append("")
        error_md.write_text("\n".join(error_lines), encoding="utf-8")


def main() -> int:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent
    runner_script = Path(args.runner_script).resolve() if args.runner_script else script_dir / "build_and_run_from_excel.py"
    excel_path = Path(args.excel).resolve()
    jmeter_bin = Path(args.jmeter_bin).resolve()
    report_root = Path(args.report_root).resolve()
    history_root = report_root / "History"
    history_root.mkdir(parents=True, exist_ok=True)

    concurrencies = [int(value.strip()) for value in args.concurrency.split(",") if value.strip()]
    if not concurrencies:
        raise ValueError("Concurrency list cannot be empty")

    preflight_auth_check(excel_path, args.auth_token)

    run_id = datetime.now().strftime("run_%Y%m%d_%H%M%S")
    run_dir = history_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    for index, concurrency in enumerate(concurrencies):
        concurrency_dir = run_dir / f"C{concurrency}"
        concurrency_dir.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable,
            str(runner_script),
            "--excel",
            str(excel_path),
            "--jmeter-bin",
            str(jmeter_bin),
            "--concurrency",
            str(concurrency),
            "--jmx",
            str(concurrency_dir / f"performance_C{concurrency}.jmx"),
            "--jtl",
            str(concurrency_dir / f"performance_C{concurrency}.jtl"),
            "--report-dir",
            str(concurrency_dir / f"html_C{concurrency}"),
            "--summary",
            str(concurrency_dir / f"压测结果汇总_C{concurrency}.md"),
            "--error-summary",
            str(concurrency_dir / f"错误分类汇总_C{concurrency}.md"),
            "--dashboard",
            str(concurrency_dir / f"压测结果总览_C{concurrency}.html"),
        ]
        if args.auth_token:
            command.extend(["--auth-token", args.auth_token])
        subprocess.run(command, check=True)
        if index < len(concurrencies) - 1:
            time.sleep(args.sleep_seconds)

    overviews = []
    details = []
    error_rows = []
    for concurrency in concurrencies:
        jtl_path = run_dir / f"C{concurrency}" / f"performance_C{concurrency}.jtl"
        overview, detail_rows, errors = summarize_jtl(jtl_path)
        overview["并发"] = concurrency
        overviews.append(overview)
        for row in detail_rows:
            row["并发"] = concurrency
            details.append(row)
        error_rows.extend(errors)

    overviews.sort(key=lambda row: int(row["并发"]))
    details.sort(key=lambda row: (int(row["并发"]), interface_group_key(str(row["接口标签"])), str(row["接口标签"])))
    error_rows.sort(key=lambda row: int(row["次数"]), reverse=True)
    write_combined_outputs(report_root, run_dir, overviews, details, error_rows)
    print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())