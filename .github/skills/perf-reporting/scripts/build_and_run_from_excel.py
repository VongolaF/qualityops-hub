#!/usr/bin/env python3
"""Build a JMeter plan from Excel/CSV input, run it, and write summaries."""

from __future__ import annotations

import argparse
import csv
import math
import shutil
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit
from xml.sax.saxutils import escape


@dataclass
class Endpoint:
    name: str
    url: str
    method: str
    body: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and run JMeter performance tests from Excel/CSV")
    parser.add_argument("--excel", required=True, help="Path to Excel/CSV input")
    parser.add_argument("--jmx", required=True, help="Output JMX file path")
    parser.add_argument("--jtl", required=True, help="Output JTL file path")
    parser.add_argument("--report-dir", required=True, help="JMeter HTML report directory")
    parser.add_argument("--summary", required=True, help="Markdown summary output path")
    parser.add_argument("--error-summary", help="Markdown error summary path")
    parser.add_argument("--dashboard", help="HTML dashboard output path")
    parser.add_argument("--jmeter-bin", required=True, help="JMeter executable path")
    parser.add_argument("--concurrency", required=True, type=int, help="Concurrency for this single run")
    parser.add_argument("--ramp-up", type=int, default=1, help="Ramp-up seconds")
    parser.add_argument("--loops", type=int, default=1, help="Loop count per thread")
    parser.add_argument("--auth-token", default="", help="Authorization token to inject into headers")
    return parser.parse_args()


def load_endpoints(input_path: Path) -> list[Endpoint]:
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        return load_endpoints_from_csv(input_path)
    return load_endpoints_from_excel(input_path)


def load_endpoints_from_csv(input_path: Path) -> list[Endpoint]:
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        rows = list(reader)

    if not rows:
        raise ValueError("CSV input is empty")

    headers = [str(value).strip() for value in rows[0]]
    data_rows = rows[1:]

    mapping = None
    try:
        mapping = detect_mapping(headers)
    except ValueError:
        if len(headers) < 3:
            raise

    endpoints = []
    for raw_row in data_rows:
        if mapping is None:
            endpoint = sequence_to_endpoint(raw_row)
        else:
            row = {headers[idx]: raw_row[idx] if idx < len(raw_row) else "" for idx in range(len(headers))}
            endpoint = row_to_endpoint(row, mapping)
        if endpoint:
            endpoints.append(endpoint)

    if not endpoints:
        raise ValueError("No valid endpoints found in CSV input")
    return endpoints


def load_endpoints_from_excel(input_path: Path) -> list[Endpoint]:
    import openpyxl

    workbook = openpyxl.load_workbook(input_path, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    headers = [cell.value if cell.value is not None else "" for cell in sheet[1]]
    normalized_headers = [str(header).strip() for header in headers]
    mapping = None
    try:
        mapping = detect_mapping(normalized_headers)
    except ValueError:
        if len(normalized_headers) < 3:
            raise

    endpoints = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        if mapping is None:
            endpoint = sequence_to_endpoint(list(row))
        else:
            row_dict = {str(headers[idx]).strip(): row[idx] for idx in range(len(headers))}
            endpoint = row_to_endpoint(row_dict, mapping)
        if endpoint:
            endpoints.append(endpoint)

    if not endpoints:
        raise ValueError("No valid endpoints found in Excel input")
    return endpoints


def detect_mapping(headers: list[str]) -> dict[str, str]:
    normalized = {normalize_header(header): header for header in headers if header}

    candidates = {
        "name": ["接口名称", "interface_name", "name"],
        "url": ["接口url", "url", "接口地址"],
        "method": ["接口类型", "method", "请求方式"],
        "body": ["接口请求参数", "request_body_json", "body", "请求参数"],
    }

    mapping = {}
    for field, aliases in candidates.items():
        for alias in aliases:
            key = normalize_header(alias)
            if key in normalized:
                mapping[field] = normalized[key]
                break

    missing = [field for field in ("name", "url", "method") if field not in mapping]
    if missing:
        raise ValueError(f"Input file is missing required columns: {missing}")

    mapping.setdefault("body", "")
    return mapping


def normalize_header(text: str) -> str:
    return "".join(str(text).strip().lower().replace("_", "").replace(" ", ""))


def row_to_endpoint(row: dict[str, object], mapping: dict[str, str]) -> Endpoint | None:
    name = clean_cell(row.get(mapping["name"], ""))
    url = clean_cell(row.get(mapping["url"], ""))
    method = clean_cell(row.get(mapping["method"], "")).upper()
    body_key = mapping.get("body", "")
    body = clean_cell(row.get(body_key, "")) if body_key else ""

    if not name and not url and not method and not body:
        return None
    if not name or not url or not method:
        raise ValueError(f"Incomplete endpoint row detected: name={name!r}, url={url!r}, method={method!r}")
    if method not in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
        raise ValueError(f"Unsupported HTTP method: {method} ({name})")
    return Endpoint(name=name, url=url, method=method, body=body)


def sequence_to_endpoint(values: list[object]) -> Endpoint | None:
    padded = list(values) + [""] * max(0, 4 - len(values))
    name = clean_cell(padded[0])
    url = clean_cell(padded[1])
    method = clean_cell(padded[2]).upper()
    body = clean_cell(padded[3])

    if not name and not url and not method and not body:
        return None
    if not name or not url or not method:
        raise ValueError(f"Incomplete endpoint row detected: name={name!r}, url={url!r}, method={method!r}")
    if method not in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
        raise ValueError(f"Unsupported HTTP method: {method} ({name})")
    return Endpoint(name=name, url=url, method=method, body=body)


def clean_cell(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def xml_line(level: int, text: str) -> str:
    return "  " * level + text


def build_jmx(endpoints: Iterable[Endpoint], concurrency: int, ramp_up: int, loops: int) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">',
        xml_line(1, '<hashTree>'),
        xml_line(2, '<TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="Excel Performance Plan">'),
        xml_line(3, '<boolProp name="TestPlan.serialize_threadgroups">false</boolProp>'),
        xml_line(3, '<boolProp name="TestPlan.functional_mode">false</boolProp>'),
        xml_line(3, '<elementProp name="TestPlan.user_defined_variables" elementType="Arguments">'),
        xml_line(4, '<collectionProp name="Arguments.arguments"/>'),
        xml_line(3, '</elementProp>'),
        xml_line(2, '</TestPlan>'),
        xml_line(2, '<hashTree>'),
        xml_line(3, '<Arguments guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables">'),
        xml_line(4, '<collectionProp name="Arguments.arguments">'),
        xml_line(5, '<elementProp name="authToken" elementType="Argument">'),
        xml_line(6, '<stringProp name="Argument.name">authToken</stringProp>'),
        xml_line(6, '<stringProp name="Argument.value">${__P(authToken,)}</stringProp>'),
        xml_line(6, '<stringProp name="Argument.metadata">=</stringProp>'),
        xml_line(5, '</elementProp>'),
        xml_line(4, '</collectionProp>'),
        xml_line(3, '</Arguments>'),
        xml_line(3, '<hashTree/>'),
        xml_line(3, '<HeaderManager guiclass="HeaderPanel" testclass="HeaderManager" testname="Global Headers" enabled="true">'),
        xml_line(4, '<collectionProp name="HeaderManager.headers">'),
        xml_line(5, '<elementProp name="" elementType="Header">'),
        xml_line(6, '<stringProp name="Header.name">Content-Type</stringProp>'),
        xml_line(6, '<stringProp name="Header.value">application/json;charset=UTF-8</stringProp>'),
        xml_line(5, '</elementProp>'),
        xml_line(5, '<elementProp name="" elementType="Header">'),
        xml_line(6, '<stringProp name="Header.name">authorization</stringProp>'),
        xml_line(6, '<stringProp name="Header.value">${authToken}</stringProp>'),
        xml_line(5, '</elementProp>'),
        xml_line(4, '</collectionProp>'),
        xml_line(3, '</HeaderManager>'),
        xml_line(3, '<hashTree/>'),
    ]

    for endpoint in endpoints:
        lines.extend(build_thread_group(endpoint, concurrency, ramp_up, loops))

    lines.extend([
        xml_line(2, '</hashTree>'),
        xml_line(1, '</hashTree>'),
        '</jmeterTestPlan>',
        '',
    ])
    return "\n".join(lines)


def build_thread_group(endpoint: Endpoint, concurrency: int, ramp_up: int, loops: int) -> list[str]:
    url = urlsplit(endpoint.url)
    path = url.path + (("?" + url.query) if url.query else "")
    label = f"{endpoint.name}_C{concurrency}"

    lines = [
        xml_line(3, f'<ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="{escape(label)}" enabled="true">'),
        xml_line(4, f'<intProp name="ThreadGroup.num_threads">{concurrency}</intProp>'),
        xml_line(4, f'<intProp name="ThreadGroup.ramp_time">{ramp_up}</intProp>'),
        xml_line(4, '<boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>'),
        xml_line(4, '<stringProp name="ThreadGroup.on_sample_error">continue</stringProp>'),
        xml_line(4, '<elementProp name="ThreadGroup.main_controller" elementType="LoopController">'),
        xml_line(5, f'<stringProp name="LoopController.loops">{loops}</stringProp>'),
        xml_line(5, '<boolProp name="LoopController.continue_forever">false</boolProp>'),
        xml_line(4, '</elementProp>'),
        xml_line(3, '</ThreadGroup>'),
        xml_line(3, '<hashTree>'),
        xml_line(4, f'<HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="{escape(label)}" enabled="true">'),
        xml_line(5, f'<stringProp name="HTTPSampler.domain">{escape(url.netloc)}</stringProp>'),
        xml_line(5, f'<stringProp name="HTTPSampler.protocol">{escape(url.scheme or "https")}</stringProp>'),
        xml_line(5, f'<stringProp name="HTTPSampler.path">{escape(path)}</stringProp>'),
        xml_line(5, f'<stringProp name="HTTPSampler.method">{escape(endpoint.method)}</stringProp>'),
        xml_line(5, '<boolProp name="HTTPSampler.follow_redirects">true</boolProp>'),
        xml_line(5, '<boolProp name="HTTPSampler.use_keepalive">true</boolProp>'),
    ]

    if endpoint.method in {"POST", "PUT", "PATCH", "DELETE"}:
        lines.extend([
            xml_line(5, '<boolProp name="HTTPSampler.postBodyRaw">true</boolProp>'),
            xml_line(5, '<elementProp name="HTTPsampler.Arguments" elementType="Arguments">'),
            xml_line(6, '<collectionProp name="Arguments.arguments">'),
            xml_line(7, '<elementProp name="" elementType="HTTPArgument">'),
            xml_line(8, '<boolProp name="HTTPArgument.always_encode">false</boolProp>'),
            xml_line(8, f'<stringProp name="Argument.value">{escape(endpoint.body)}</stringProp>'),
            xml_line(8, '<stringProp name="Argument.metadata">=</stringProp>'),
            xml_line(7, '</elementProp>'),
            xml_line(6, '</collectionProp>'),
            xml_line(5, '</elementProp>'),
        ])
    else:
        lines.extend([
            xml_line(5, '<elementProp name="HTTPsampler.Arguments" elementType="Arguments">'),
            xml_line(6, '<collectionProp name="Arguments.arguments"/>'),
            xml_line(5, '</elementProp>'),
        ])

    lines.extend([
        xml_line(4, '</HTTPSamplerProxy>'),
        xml_line(4, '<hashTree/>'),
        xml_line(3, '</hashTree>'),
    ])
    return lines


def run_jmeter(args: argparse.Namespace) -> None:
    jmx_path = Path(args.jmx)
    jtl_path = Path(args.jtl)
    report_dir = Path(args.report_dir)
    summary_path = Path(args.summary)
    error_summary_path = Path(args.error_summary) if args.error_summary else None
    dashboard_path = Path(args.dashboard) if args.dashboard else None

    jmx_path.parent.mkdir(parents=True, exist_ok=True)
    jtl_path.parent.mkdir(parents=True, exist_ok=True)
    report_dir.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    if error_summary_path:
        error_summary_path.parent.mkdir(parents=True, exist_ok=True)
    if dashboard_path:
        dashboard_path.parent.mkdir(parents=True, exist_ok=True)

    if report_dir.exists():
        shutil.rmtree(report_dir)
    if jtl_path.exists():
        jtl_path.unlink()

    command = [
        str(Path(args.jmeter_bin).resolve()),
        "-n",
        "-t",
        str(jmx_path),
        "-l",
        str(jtl_path),
        "-e",
        "-o",
        str(report_dir),
    ]
    if args.auth_token:
        command.append(f"-JauthToken={args.auth_token}")

    subprocess.run(command, check=True)


def percentile(values: list[int], point: float) -> int:
    if not values:
        return 0
    sorted_values = sorted(values)
    if len(sorted_values) == 1:
        return sorted_values[0]
    index = (len(sorted_values) - 1) * point
    floor_index = math.floor(index)
    ceil_index = math.ceil(index)
    if floor_index == ceil_index:
        return sorted_values[int(index)]
    return int(sorted_values[floor_index] + (sorted_values[ceil_index] - sorted_values[floor_index]) * (index - floor_index))


def summarize_jtl(jtl_path: Path) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]]]:
    by_label: dict[str, dict[str, object]] = defaultdict(
        lambda: {
            "elapsed": [],
            "count": 0,
            "errors": 0,
            "min_ts": None,
            "max_ts": None,
            "url": "",
            "error_buckets": defaultdict(int),
        }
    )

    total = 0
    errors = 0
    all_elapsed: list[int] = []
    min_ts = None
    max_ts = None

    with jtl_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            label = row.get("label", "")
            elapsed = int(float(row.get("elapsed", 0) or 0))
            success = str(row.get("success", "")).lower() == "true"
            ts = int(float(row.get("timeStamp", 0) or 0))

            entry = by_label[label]
            entry["elapsed"].append(elapsed)
            entry["count"] += 1
            entry["errors"] += 0 if success else 1
            entry["url"] = row.get("URL", "")
            entry["min_ts"] = ts if entry["min_ts"] is None else min(entry["min_ts"], ts)
            entry["max_ts"] = ts if entry["max_ts"] is None else max(entry["max_ts"], ts)

            if not success:
                bucket = (row.get("responseCode", ""), row.get("responseMessage", ""))
                entry["error_buckets"][bucket] += 1

            total += 1
            errors += 0 if success else 1
            all_elapsed.append(elapsed)
            min_ts = ts if min_ts is None else min(min_ts, ts)
            max_ts = ts if max_ts is None else max(max_ts, ts)

    duration = max(((max_ts - min_ts) / 1000.0 if min_ts is not None and max_ts is not None else 0.0), 1e-9)
    overview = {
        "总请求数": total,
        "错误数": errors,
        "错误率": f"{(errors / total * 100) if total else 0:.2f}%",
        "平均响应(ms)": f"{(sum(all_elapsed) / len(all_elapsed)) if all_elapsed else 0:.2f}",
        "P90(ms)": percentile(all_elapsed, 0.90),
        "P95(ms)": percentile(all_elapsed, 0.95),
        "吞吐量(req/s)": f"{(total / duration):.2f}",
    }

    details = []
    error_rows = []
    for label, entry in sorted(by_label.items()):
        elapsed_values = entry["elapsed"]
        count = entry["count"]
        error_count = entry["errors"]
        label_duration = max(((entry["max_ts"] - entry["min_ts"]) / 1000.0 if entry["min_ts"] is not None and entry["max_ts"] is not None else 0.0), 1e-9)
        details.append(
            {
                "接口标签": label,
                "采样数": count,
                "错误数": error_count,
                "错误率": f"{(error_count / count * 100) if count else 0:.2f}%",
                "平均响应(ms)": f"{(sum(elapsed_values) / count) if count else 0:.2f}",
                "P90(ms)": percentile(elapsed_values, 0.90),
                "P95(ms)": percentile(elapsed_values, 0.95),
                "最小(ms)": min(elapsed_values) if elapsed_values else 0,
                "最大(ms)": max(elapsed_values) if elapsed_values else 0,
                "吞吐量(req/s)": f"{(count / label_duration):.2f}",
                "URL": entry["url"],
            }
        )
        for (code, message), bucket_count in sorted(entry["error_buckets"].items(), key=lambda item: item[1], reverse=True):
            error_rows.append(
                {
                    "接口标签": label,
                    "错误码": code,
                    "错误信息": message,
                    "次数": bucket_count,
                }
            )

    return overview, details, error_rows


def write_markdown_summary(overview: dict[str, object], details: list[dict[str, object]], path: Path) -> None:
    lines = [
        "# 压测结果汇总",
        "",
        f"- 总请求数：{overview['总请求数']}",
        f"- 错误数：{overview['错误数']}",
        f"- 错误率：{overview['错误率']}",
        f"- 平均响应(ms)：{overview['平均响应(ms)']}",
        f"- P90(ms)：{overview['P90(ms)']}",
        f"- P95(ms)：{overview['P95(ms)']}",
        f"- 吞吐量(req/s)：{overview['吞吐量(req/s)']}",
        "",
        "| 接口标签 | 采样数 | 错误数 | 错误率 | 平均响应(ms) | P90(ms) | P95(ms) | 最小(ms) | 最大(ms) | 吞吐量(req/s) | URL |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in details:
        lines.append(
            "| {接口标签} | {采样数} | {错误数} | {错误率} | {平均响应(ms)} | {P90(ms)} | {P95(ms)} | {最小(ms)} | {最大(ms)} | {吞吐量(req/s)} | {URL} |".format(**row)
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_error_summary(error_rows: list[dict[str, object]], path: Path | None) -> None:
    if path is None:
        return
    lines = [
        "# 错误分类汇总",
        "",
        "| 接口标签 | 错误码 | 错误信息 | 次数 |",
        "|---|---|---|---:|",
    ]
    for row in error_rows:
        lines.append("| {接口标签} | {错误码} | {错误信息} | {次数} |".format(**row))
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_dashboard(overview: dict[str, object], details: list[dict[str, object]], dashboard_path: Path | None) -> None:
    if dashboard_path is None:
        return
    rows = []
    for row in details:
        rows.append(
            "<tr>"
            f"<td>{escape(str(row['接口标签']))}</td>"
            f"<td>{row['采样数']}</td>"
            f"<td>{row['错误数']}</td>"
            f"<td>{escape(str(row['错误率']))}</td>"
            f"<td>{escape(str(row['平均响应(ms)']))}</td>"
            f"<td>{row['P90(ms)']}</td>"
            f"<td>{row['P95(ms)']}</td>"
            f"<td>{escape(str(row['吞吐量(req/s)']))}</td>"
            "</tr>"
        )

    html = f"""<!doctype html>
<html lang=\"zh-CN\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>压测结果总览</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 24px; color: #1f2937; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 20px; }}
    .card {{ border: 1px solid #d1d5db; border-radius: 10px; padding: 14px; background: #f9fafb; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ border: 1px solid #e5e7eb; padding: 8px; text-align: left; }}
    th {{ background: #f3f4f6; }}
  </style>
</head>
<body>
  <h1>压测结果总览</h1>
  <div class=\"metrics\">
    <div class=\"card\"><strong>总请求数</strong><div>{overview['总请求数']}</div></div>
    <div class=\"card\"><strong>错误数</strong><div>{overview['错误数']}</div></div>
    <div class=\"card\"><strong>错误率</strong><div>{escape(str(overview['错误率']))}</div></div>
    <div class=\"card\"><strong>平均响应(ms)</strong><div>{escape(str(overview['平均响应(ms)']))}</div></div>
    <div class=\"card\"><strong>P95(ms)</strong><div>{overview['P95(ms)']}</div></div>
    <div class=\"card\"><strong>吞吐量(req/s)</strong><div>{escape(str(overview['吞吐量(req/s)']))}</div></div>
  </div>
  <table>
    <thead>
      <tr><th>接口标签</th><th>采样数</th><th>错误数</th><th>错误率</th><th>平均响应(ms)</th><th>P90(ms)</th><th>P95(ms)</th><th>吞吐量(req/s)</th></tr>
    </thead>
    <tbody>
      {''.join(rows)}
    </tbody>
  </table>
</body>
</html>
"""
    dashboard_path.write_text(html, encoding="utf-8")


def main() -> int:
    args = parse_args()
    endpoints = load_endpoints(Path(args.excel).resolve())
    jmx_content = build_jmx(endpoints, args.concurrency, args.ramp_up, args.loops)
    Path(args.jmx).parent.mkdir(parents=True, exist_ok=True)
    Path(args.jmx).write_text(jmx_content, encoding="utf-8")
    run_jmeter(args)
    overview, details, error_rows = summarize_jtl(Path(args.jtl))
    write_markdown_summary(overview, details, Path(args.summary))
    write_error_summary(error_rows, Path(args.error_summary) if args.error_summary else None)
    write_dashboard(overview, details, Path(args.dashboard) if args.dashboard else None)
    print(Path(args.summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())