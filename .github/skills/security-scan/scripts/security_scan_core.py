#!/usr/bin/env python3
"""Prepare and run the security-scan phase1 workflow for approved internal targets."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.request import Request, build_opener


ENV_CHOICES = ("test", "staging", "lab")
SCAN_MODE_CHOICES = ("observe-only", "safe-validation")
EXECUTION_BACKEND_CHOICES = ("http-client", "browser-assisted")
CASE_CHOICES = ("TC-01", "TC-02", "TC-03")
PROFILE_CASES = {
    "quick-win": ("TC-01", "TC-02"),
    "quick-win-with-xss": ("TC-01", "TC-02", "TC-03"),
}
PROFILE_CHOICES = tuple(PROFILE_CASES.keys())
DEFAULT_PROFILE = "quick-win"
DEFAULT_CASES = PROFILE_CASES[DEFAULT_PROFILE]
LOCAL_TARGET_HOSTS = {"localhost", "127.0.0.1", "::1"}
DEFAULT_NONPROD_HOST_TOKENS = (
    "test",
    "tst",
    "staging",
    "stage",
    "lab",
    "sandbox",
    "qa",
    "uat",
    "dev",
    "local",
    "internal",
)
DEFAULT_BLOCKED_TARGET_TOKENS = ("prod", "production", "live")
SENSITIVE_QUERY_KEYS = {
    "access_token",
    "api_key",
    "apikey",
    "auth",
    "authorization",
    "code",
    "key",
    "pass",
    "passwd",
    "password",
    "secret",
    "session",
    "token",
}
SSRF_PARAM_HINTS = {
    "callback",
    "continue",
    "dest",
    "endpoint",
    "file",
    "image",
    "link",
    "next",
    "path",
    "redirect",
    "return",
    "returnurl",
    "target",
    "uri",
    "url",
}
REFLECTION_PARAM_HINTS = {
    "comment",
    "input",
    "keyword",
    "message",
    "name",
    "note",
    "q",
    "query",
    "redirect",
    "returnurl",
    "search",
    "text",
}
SQL_ERROR_PATTERNS = (
    r"sql syntax",
    r"sqlstate",
    r"unterminated quoted string",
    r"sqlite",
    r"mysql",
    r"postgres",
    r"psql",
    r"ora-\d+",
    r"pdoexception",
    r"quoted string not properly terminated",
)
COMMAND_ERROR_PATTERNS = (
    r"/bin/sh",
    r"cmd\.exe",
    r"unexpected token",
    r"syntax error",
    r"not recognized as an internal or external command",
    r"cannot execute",
)
SSRF_BLOCK_PATTERNS = (
    r"blocked",
    r"denied",
    r"forbidden host",
    r"localhost is not allowed",
    r"private address",
)
SSRF_FETCH_PATTERNS = (
    r"connection refused",
    r"timed out",
    r"econnrefused",
    r"failed to fetch",
    r"error fetching",
)
STATIC_INCLUDE_SUFFIXES = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".cs",
    ".go",
    ".rb",
    ".php",
    ".json",
    ".yml",
    ".yaml",
    ".xml",
    ".html",
    ".vue",
    ".properties",
    ".conf",
    ".ini",
    ".toml",
    ".sh",
    ".ps1",
    ".env",
}
STATIC_SKIP_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "coverage",
    "docs",
    "doc",
    "fixtures",
    "samples",
    "reports",
    "report",
    "output",
    "tmp",
    "temp",
}
PLACEHOLDER_TOKENS = {
    "example",
    "sample",
    "dummy",
    "placeholder",
    "changeme",
    "your_",
    "your-",
    "xxxxx",
    "<secret>",
    "<token>",
    "<password>",
}
MAX_BODY_BYTES = 20000
MAX_SNIPPET_CHARS = 1000
RUNNER_VERSION = "0.1.0"
RUNNER_NAME = "security-scan"
RUNNER_SLUG = "security-scan"

WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAYLOADS_PATH = PROJECT_ROOT / "references" / "security-payloads.json"

CASE_METADATA = {
    "TC-01": {"title": "API 信息暴露（Swagger/OpenAPI）", "detection_mode": "dynamic"},
    "TC-02": {"title": "API 信息暴露（Actuator）", "detection_mode": "dynamic"},
    "TC-03": {"title": "跨站脚本（XSS）", "detection_mode": "dynamic"},
    "TC-04": {"title": "凭证硬编码/密钥泄露", "detection_mode": "static"},
    "TC-05": {"title": "注入（SQL/命令注入）", "detection_mode": "dynamic"},
    "TC-06": {"title": "服务器端请求伪造（SSRF）", "detection_mode": "dynamic"},
    "TC-07": {"title": "文件上传校验与滥用防护", "detection_mode": "dynamic"},
    "TC-08": {"title": "URL/Query 传输敏感信息", "detection_mode": "dynamic"},
}
ACTIVE_MUTATION_CASES = {"TC-03"}
BROWSER_ASSISTED_DYNAMIC_CASES = {"TC-01", "TC-02"}
HIGH_RISK_ACTUATOR_PATHS = {
    "/actuator/configprops",
    "/actuator/env",
    "/actuator/heapdump",
    "/actuator/logfile",
    "/actuator/shutdown",
    "/actuator/threaddump",
}
BROWSER_PENDING_RESULTS = {"pending_browser_execution", "pending_browser_confirmation"}
SWAGGER_UI_HINTS = ("swagger ui", "swagger-ui", "knife4j", "redoc", "scalar")
OPENAPI_DOCUMENT_HINTS = ('"openapi"', '"swagger"', "openapi:", "swagger:")
BROWSER_VISIBLE_OPENAPI_UI_HINTS = ("oas 3.0", "openapi 3.0", "openapi 3")
ACTUATOR_GENERIC_JSON_HINTS = (
    '"activeprofiles"',
    '"beans"',
    '"cachemanagers"',
    '"changeSets"',
    '"components"',
    '"configuredlevel"',
    '"contexts"',
    '"effectivelevel"',
    '"groups"',
    '"handler"',
    '"measurements"',
    '"names"',
    '"positiveMatches"',
    '"propertysources"',
    '"status"',
    '"threads"',
)
ACTUATOR_JSON_SIGNATURE_HINTS = {
    "auditevents": ('"events"', '"audit"'),
    "beans": ('"beans"', '"contexts"'),
    "caches": ('"cachemanagers"', '"caches"'),
    "conditions": ('"positiveMatches"', '"negativeMatches"', '"contexts"'),
    "configprops": ('"contexts"', '"beans"', '"prefix"'),
    "env": ('"activeprofiles"', '"propertysources"'),
    "flyway": ('"flywayBeans"', '"migrations"', '"contexts"'),
    "health": ('"status"', '"components"'),
    "httpexchanges": ('"exchanges"', '"request"', '"principal"'),
    "integrationgraph": ('"nodes"', '"links"', '"contentDescriptor"'),
    "liquibase": ('"liquibaseBeans"', '"changeSets"', '"contexts"'),
    "loggers": ('"configuredlevel"', '"effectivelevel"', '"levels"'),
    "mappings": ('"contexts"', '"dispatcherServlets"', '"handler"'),
    "metrics": ('"names"', '"measurements"', '"availableTags"'),
    "quartz": ('"groups"', '"jobs"', '"triggers"'),
    "scheduledtasks": ('"cron"', '"fixedDelay"', '"fixedRate"'),
    "sessions": ('"sessions"', '"defaultMaxInactiveInterval"'),
    "shutdown": ('"message"', '"shutting down"'),
    "startup": ('"timeline"', '"startupStep"', '"name"'),
    "threaddump": ('"threads"', '"threadName"', '"threadState"'),
}
ACTUATOR_PROMETHEUS_HINTS = ("# help", "# type", "jvm_", "process_", "http_server_requests")
ACTUATOR_BINARY_CONTENT_TYPES = {"application/octet-stream", "application/x-hprof", "application/zip", "application/gzip"}
UPLOAD_PROBE_CONTENT = b"security-scan-upload-probe\n"


@dataclass
class PreparedRun:
    workspace_name: str
    run_dir: Path
    request_path: Path
    plan_path: Path
    browser_plan_path: Path
    browser_results_template_path: Path
    probe_results_path: Path
    command_path: Path
    checklist_path: Path
    summary_path: Path
    findings_path: Path
    case_summary_path: Path
    warnings: list[str] = field(default_factory=list)


@dataclass
class InputField:
    name: str
    field_type: str
    value: str = ""


@dataclass
class DiscoveredForm:
    action: str
    method: str
    enctype: str
    inputs: list[InputField]


@dataclass
class HttpObservation:
    request_url: str
    final_url: str
    method: str
    status: int | None
    error: str | None
    content_type: str
    body_snippet: str


@dataclass(frozen=True)
class BrowserObservation:
    tc_id: str
    request_url: str
    method: str
    path: str
    parameter: str
    probe: str
    result: str
    note: str
    response: HttpObservation


@dataclass(frozen=True)
class XssProbeTarget:
    url: str
    method: str
    parameter: str
    transport: str
    fields: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class StaticSecretRule:
    rule_id: str
    severity: str
    title: str
    pattern: re.Pattern[str]
    min_length: int


STATIC_SECRET_RULES = (
    StaticSecretRule(
        rule_id="API_KEY_LITERAL",
        severity="medium",
        title="Hardcoded API key candidate",
        pattern=re.compile(
            r'["\']?(?:api[_-]?key|apikey|x-api-key)["\']?\s*[:=]\s*["\'](?P<value>[^"\']{8,})["\']',
            re.IGNORECASE,
        ),
        min_length=8,
    ),
    StaticSecretRule(
        rule_id="CLIENT_SECRET_LITERAL",
        severity="high",
        title="Hardcoded client or app secret candidate",
        pattern=re.compile(
            r'["\']?(?:client[_-]?secret|app[_-]?secret|private[_-]?key|secret)["\']?\s*[:=]\s*["\'](?P<value>[^"\']{12,})["\']',
            re.IGNORECASE,
        ),
        min_length=12,
    ),
    StaticSecretRule(
        rule_id="PASSWORD_LITERAL",
        severity="high",
        title="Hardcoded password candidate",
        pattern=re.compile(
            r'["\']?(?:password|passwd|pwd)["\']?\s*[:=]\s*["\'](?P<value>[^"\']{4,})["\']',
            re.IGNORECASE,
        ),
        min_length=4,
    ),
    StaticSecretRule(
        rule_id="AUTHORIZATION_BEARER_LITERAL",
        severity="high",
        title="Hardcoded Bearer token candidate",
        pattern=re.compile(
            r'["\']?authorization["\']?\s*[:=]\s*["\']Bearer\s+(?P<value>[A-Za-z0-9._\-+/=]{8,})["\']',
            re.IGNORECASE,
        ),
        min_length=8,
    ),
    StaticSecretRule(
        rule_id="URL_SECRET_QUERY_LITERAL",
        severity="medium",
        title="Secret-looking URL query literal candidate",
        pattern=re.compile(
            r'https?://[^\s"\']+[?&](?:access_token|api[_-]?key|apikey|password|secret|token)=(?P<value>[^&\s"\']+)',
            re.IGNORECASE,
        ),
        min_length=6,
    ),
    StaticSecretRule(
        rule_id="BASIC_AUTH_URL_LITERAL",
        severity="high",
        title="Basic auth credential in URL candidate",
        pattern=re.compile(
            r'https?://(?P<value>[^/:\s"\']+:[^@/\s"\']+)@',
            re.IGNORECASE,
        ),
        min_length=3,
    ),
)


class DiscoveryParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self.forms: list[DiscoveredForm] = []
        self.links: list[str] = []
        self._current_form: DiscoveredForm | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {key.lower(): value or "" for key, value in attrs}
        if tag.lower() == "a":
            href = attr_map.get("href", "")
            if href:
                self.links.append(urljoin(self.base_url, href))
            return

        if tag.lower() == "form":
            action = urljoin(self.base_url, attr_map.get("action", "") or self.base_url)
            method = (attr_map.get("method", "get") or "get").lower()
            enctype = (attr_map.get("enctype", "application/x-www-form-urlencoded") or "application/x-www-form-urlencoded").lower()
            self._current_form = DiscoveredForm(action=action, method=method, enctype=enctype, inputs=[])
            return

        if tag.lower() == "input" and self._current_form is not None:
            name = attr_map.get("name", "").strip()
            if not name:
                return
            field_type = (attr_map.get("type", "text") or "text").lower()
            value = attr_map.get("value", "")
            self._current_form.inputs.append(InputField(name=name, field_type=field_type, value=value))

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "form" and self._current_form is not None:
            self.forms.append(self._current_form)
            self._current_form = None


def emit(payload: dict[str, Any], exit_code: int = 0) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    raise SystemExit(exit_code)


def load_payload_catalog() -> dict[str, list[str]]:
    payload = json.loads(PAYLOADS_PATH.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        emit({"error": f"invalid payload catalog: {PAYLOADS_PATH}"}, 2)
    return {
        "swagger_paths": list(payload.get("swagger_paths", [])),
        "actuator_paths": list(payload.get("actuator_paths", [])),
        "xss_reference_payloads": list(payload.get("xss_reference_payloads", [])),
    }


def parse_csv_list(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def cases_for_profile(profile: str) -> list[str]:
    return list(PROFILE_CASES[profile])


def sanitize_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-") or "scan"


def wrapper_python_command() -> str:
    return os.environ.get("SECURITY_SCAN_PYTHON") or "python"


def host_matches_rule(host: str, rule: str) -> bool:
    normalized_host = host.lower()
    normalized_rule = rule.strip().lower()
    if not normalized_rule:
        return False
    if normalized_rule.startswith("."):
        return normalized_host.endswith(normalized_rule)
    return normalized_host == normalized_rule or normalized_host.endswith(f".{normalized_rule}")


def target_is_local(host: str) -> bool:
    return host.lower() in LOCAL_TARGET_HOSTS


def validate_scope(target_url: str, environment: str) -> list[str]:
    warnings: list[str] = []
    parsed = urlparse(target_url)
    if parsed.scheme not in {"http", "https"}:
        emit({"error": "target-url must use http or https"}, 2)
    host = parsed.hostname
    if not host:
        emit({"error": "target-url must include a hostname"}, 2)

    blocked_tokens = parse_csv_list(os.environ.get("SECURITY_SCAN_BLOCKED_TARGET_TOKENS")) or list(
        DEFAULT_BLOCKED_TARGET_TOKENS
    )
    lowered_host = host.lower()
    if any(token in lowered_host for token in blocked_tokens):
        emit({"error": f"target host {host} is blocked by SECURITY_SCAN_BLOCKED_TARGET_TOKENS"}, 2)

    if target_is_local(host):
        return warnings

    allowed_rules = parse_csv_list(os.environ.get("SECURITY_SCAN_ALLOWED_TARGET_HOSTS"))
    if not allowed_rules:
        emit({"error": "SECURITY_SCAN_ALLOWED_TARGET_HOSTS is required for non-local target URLs"}, 2)
    if not any(host_matches_rule(host, rule) for rule in allowed_rules):
        emit({"error": f"target host {host} is outside SECURITY_SCAN_ALLOWED_TARGET_HOSTS"}, 2)

    nonprod_tokens = parse_csv_list(os.environ.get("SECURITY_SCAN_NONPROD_HOST_TOKENS")) or list(
        DEFAULT_NONPROD_HOST_TOKENS
    )
    if not any(token in lowered_host for token in nonprod_tokens):
        warnings.append(
            f"target host {host} does not contain a typical non-production token for environment {environment}"
        )
    return warnings


def runtime_warnings(args: argparse.Namespace) -> list[str]:
    warnings: list[str] = []
    if "TC-04" in args.cases and not args.static_target:
        warnings.append("TC-04 selected without static-target; local secret scan will be skipped")
    if args.scan_mode == "observe-only" and any(case in ACTIVE_MUTATION_CASES for case in args.cases):
        warnings.append("observe-only mode selected; mutation-based cases will run in discovery-limited mode")
    if args.execution_backend == "browser-assisted":
        if args.headers_file or args.cookie_file:
            warnings.append(
                "browser-assisted backend does not replay headers-file or cookie-file; use a shared authenticated browser page instead"
            )
        deferred_cases = sorted(
            case_id for case_id in args.cases if case_id not in BROWSER_ASSISTED_DYNAMIC_CASES and case_id != "TC-04"
        )
        if deferred_cases:
            warnings.append(
                "browser-assisted backend only automates TC-01 and TC-02 today; defer manual review for: "
                + ", ".join(deferred_cases)
            )
        if args.enable_upload_probes:
            warnings.append("browser-assisted backend ignores upload probes; upload testing remains manual")
    return warnings


def build_run_dir(workspace_name: str) -> Path:
    run_root = Path.home() / ".security-scan" / "runs"
    run_root.mkdir(parents=True, exist_ok=True)
    return run_root / workspace_name


def command_text(command: list[str]) -> str:
    return " ".join([subprocess_quote(part) for part in command])


def subprocess_quote(value: str) -> str:
    if re.search(r'\s|"', value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def build_run_command(args: argparse.Namespace, workspace_name: str) -> str:
    command = [wrapper_python_command(), str(Path(__file__).resolve().with_name("security_scan_skill.py")), "run"]
    command.extend(["--target-url", args.target_url])
    command.extend(["--environment", args.environment])
    command.extend(["--approval-id", args.approval_id])
    command.extend(["--scan-mode", args.scan_mode])
    command.extend(["--execution-backend", args.execution_backend])
    command.extend(["--workspace-name", workspace_name])
    command.extend(["--profile", args.profile])
    if args.case_selection_mode == "manual":
        command.extend(["--cases", ",".join(args.cases)])
    if args.headers_file:
        command.extend(["--headers-file", args.headers_file])
    if args.cookie_file:
        command.extend(["--cookie-file", args.cookie_file])
    if args.static_target:
        command.extend(["--static-target", args.static_target])
    if args.enable_upload_probes:
        command.append("--enable-upload-probes")
    command.extend(["--timeout", str(args.timeout)])
    return command_text(command)


def build_browser_probe_plan(args: argparse.Namespace, payload_catalog: dict[str, list[str]]) -> dict[str, Any]:
    def grouped_probe_urls(paths: list[str]) -> list[dict[str, str]]:
        probes: list[dict[str, str]] = []
        seen: set[str] = set()
        for path in paths:
            for candidate_url in candidate_probe_urls(args.target_url, path):
                if candidate_url in seen:
                    continue
                seen.add(candidate_url)
                probes.append({"path": path, "url": candidate_url})
        return probes

    deferred_cases = sorted(
        case_id for case_id in args.cases if case_id not in BROWSER_ASSISTED_DYNAMIC_CASES and case_id != "TC-04"
    )
    landing_actions = [
        "Open the target URL in the shared browser context.",
        "Record the final URL, visible status text, and whether the page loads successfully.",
    ]
    if "TC-03" in args.cases:
        landing_actions.extend(
            [
                "Follow the TC-03 probe group to confirm raw, escaped, or absent reflection in visible browser inputs.",
            ]
        )

    probe_groups: list[dict[str, Any]] = []
    if "TC-01" in args.cases:
        probe_groups.append(
            {
                "tc_id": "TC-01",
                "title": CASE_METADATA["TC-01"]["title"],
                "success_statuses": [200],
                "review_notes": [
                    "Treat a 200 response as confirmed exposure.",
                    "Treat 401, 403, and 404 as non-exposed for this lightweight workflow.",
                ],
                "probes": grouped_probe_urls(payload_catalog["swagger_paths"]),
            }
        )
    if "TC-02" in args.cases:
        probe_groups.append(
            {
                "tc_id": "TC-02",
                "title": CASE_METADATA["TC-02"]["title"],
                "success_statuses": [200],
                "review_notes": [
                    "Treat a 200 response as confirmed exposure.",
                    "Prioritize env, heapdump, logfile, shutdown, and threaddump if they respond.",
                ],
                "probes": grouped_probe_urls(payload_catalog["actuator_paths"]),
            }
        )
    if "TC-03" in args.cases:
        probe_groups.append(
            {
                "tc_id": "TC-03",
                "title": CASE_METADATA["TC-03"]["title"],
                "success_statuses": [],
                "review_notes": [
                    "Use an inert marker such as BBA_XSS_BROWSER_<id><bba>; do not use active exploit payloads.",
                    "Try visible query, search, comment, message, name, or text inputs first.",
                    "Treat a marker that becomes visible only after client-side rendering, route changes, tables, cards, or toast messages as candidate_reflection and note the DOM-visible location.",
                    "Record the concrete action chain you used, for example landing page -> input field -> submit -> rendered location.",
                    "If a POST or JSON form exists, submit only the inert marker and record whether reflection is raw, escaped, or absent.",
                ],
                "probes": [
                    {
                        "url": args.target_url,
                        "parameter_hints": sorted(REFLECTION_PARAM_HINTS),
                        "allowed_methods": ["GET", "POST"],
                        "transport_hints": ["query", "form", "json"],
                        "result_mapping": {
                            "candidate_reflection": "marker is visible raw in rendered UI or DOM-visible text",
                            "escaped_reflection_control": "marker is visible only in escaped form such as &lt;bba&gt; or \\u003cbba\\u003e",
                            "no_reflection_signal": "marker is not visible in the rendered page after the interaction completes",
                        },
                    }
                ],
            }
        )

    return {
        "target_url": args.target_url,
        "execution_backend": args.execution_backend,
        "profile": args.profile,
        "cases": args.cases,
        "landing_page": {"url": args.target_url, "actions": landing_actions},
        "probe_groups": probe_groups,
        "static_cases": [case_id for case_id in args.cases if case_id == "TC-04"],
        "deferred_cases": deferred_cases,
        "notes": [
            "Use browser execution only for approved internal targets and non-production environments.",
            "Keep TLS verification enabled; do not bypass certificate errors.",
            "Do not export cookies or authenticated browser storage into files for this workflow.",
        ],
    }


def build_review_checklist(args: argparse.Namespace, warnings: list[str]) -> str:
    lines = [
        f"Review checklist for {RUNNER_NAME}",
        "",
        f"Target: {args.target_url}",
        f"Environment: {args.environment}",
        f"Approval ID: {args.approval_id}",
        f"Scan mode: {args.scan_mode}",
        f"Execution backend: {args.execution_backend}",
        f"Profile: {args.profile}",
        f"Selected cases: {', '.join(args.cases)}",
        "",
        "Before run:",
        "- Confirm the target is approved and non-production.",
        "- Confirm runtime headers or cookies are stored locally, not in source control.",
        "",
        "After run:",
        "- Review probe-results.json for per-request request and response records.",
        "- Review normalized-findings.json for candidate versus confirmed findings.",
        "- Review case-summary.json for per-case coverage and skipped cases.",
        "- Review review-summary.json for severity totals and warnings.",
        "- Manually validate candidate-only findings before escalation.",
    ]
    if args.execution_backend == "browser-assisted":
        lines.extend(
            [
                "",
                "Browser-assisted steps:",
                "- Use browser-probe-plan.json as the source of truth for landing page review and appended path probes.",
                "- Use browser-results-template.json as the working file for batch TC-01 and TC-02 browser observations.",
                "- Use probe-results.json to record pending or completed probe states per path.",
                "- Use the shared browser context instead of replaying headers-file or cookie-file values.",
                "- Fill status, final_url, content_type, and a short body_snippet for each TC-01 and TC-02 row before finalize-browser.",
                "- Leave result blank for TC-01 and TC-02 unless a manual override is required; finalize-browser will apply semantic confirmation.",
                "- Confirm Swagger or Actuator exposure from product signatures, not from HTTP 200 alone.",
            ]
        )
    if warnings:
        lines.extend(["", "Warnings:"])
        lines.extend([f"- {warning}" for warning in warnings])
    return "\n".join(lines) + "\n"


def prepare_run_package(args: argparse.Namespace, payload_catalog: dict[str, list[str]]) -> PreparedRun:
    target_host = urlparse(args.target_url).hostname or "target"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    workspace_name = args.workspace_name or f"{timestamp}-{sanitize_name(target_host)}"
    warnings = validate_scope(args.target_url, args.environment)
    warnings.extend(runtime_warnings(args))
    run_dir = build_run_dir(workspace_name)
    run_dir.mkdir(parents=True, exist_ok=True)

    request_path = run_dir / "request.json"
    plan_path = run_dir / "probe-plan.json"
    browser_plan_path = run_dir / "browser-probe-plan.json"
    browser_results_template_path = run_dir / "browser-results-template.json"
    probe_results_path = run_dir / "probe-results.json"
    command_path = run_dir / "recommended-command.txt"
    checklist_path = run_dir / "review-checklist.txt"
    summary_path = run_dir / "review-summary.json"
    findings_path = run_dir / "normalized-findings.json"
    case_summary_path = run_dir / "case-summary.json"

    request_payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "runner_version": RUNNER_VERSION,
        "target_url": args.target_url,
        "environment": args.environment,
        "approval_id": args.approval_id,
        "scan_mode": args.scan_mode,
        "execution_backend": args.execution_backend,
        "profile": args.profile,
        "case_selection_mode": args.case_selection_mode,
        "cases": args.cases,
        "headers_file": bool(args.headers_file),
        "cookie_file": bool(args.cookie_file),
        "static_target": args.static_target or "",
        "enable_upload_probes": args.enable_upload_probes,
        "timeout": args.timeout,
    }
    plan_payload = {
        "target_url": args.target_url,
        "scan_mode": args.scan_mode,
        "execution_backend": args.execution_backend,
        "profile": args.profile,
        "cases": args.cases,
        "case_map": {case_id: CASE_METADATA[case_id] for case_id in args.cases},
        "notes": {
            "observe_only": "discovery only, no parameter mutation or benign upload probe",
            "safe_validation": "lightweight parameter mutation and optional benign upload probe",
            "xss_mode": "MVP uses inert reflection markers only, not active exploit payloads",
        },
        "candidate_paths": {
            "swagger": payload_catalog["swagger_paths"],
            "actuator": payload_catalog["actuator_paths"],
        },
        "xss_reference_payload_count": len(payload_catalog["xss_reference_payloads"]),
    }

    request_path.write_text(json.dumps(request_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    plan_path.write_text(json.dumps(plan_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    browser_plan_path.write_text(
        json.dumps(build_browser_probe_plan(args, payload_catalog), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if args.execution_backend == "browser-assisted":
        browser_results_template_path.write_text(
            json.dumps(
                build_browser_results_template(browser_pending_probe_results(args, payload_catalog)),
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    command_path.write_text(build_run_command(args, workspace_name) + "\n", encoding="utf-8")
    checklist_path.write_text(build_review_checklist(args, warnings), encoding="utf-8")
    if not summary_path.exists():
        summary_path.write_text(json.dumps({"status": "prepared", "findings": 0}, indent=2), encoding="utf-8")
    if not findings_path.exists():
        findings_path.write_text("[]\n", encoding="utf-8")
    if not case_summary_path.exists():
        case_summary_path.write_text("[]\n", encoding="utf-8")
    if not probe_results_path.exists():
        probe_results_path.write_text("[]\n", encoding="utf-8")

    return PreparedRun(
        workspace_name=workspace_name,
        run_dir=run_dir,
        request_path=request_path,
        plan_path=plan_path,
        browser_plan_path=browser_plan_path,
        browser_results_template_path=browser_results_template_path,
        probe_results_path=probe_results_path,
        command_path=command_path,
        checklist_path=checklist_path,
        summary_path=summary_path,
        findings_path=findings_path,
        case_summary_path=case_summary_path,
        warnings=warnings,
    )


def load_headers(headers_file: str | None, cookie_file: str | None) -> dict[str, str]:
    headers = {"User-Agent": f"{RUNNER_SLUG}/{RUNNER_VERSION}", "Accept": "*/*"}
    if headers_file:
        loaded = json.loads(Path(headers_file).expanduser().read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            emit({"error": "headers-file must contain a JSON object"}, 2)
        for key, value in loaded.items():
            if not isinstance(key, str) or not isinstance(value, str):
                emit({"error": "headers-file must map strings to strings"}, 2)
            headers[key] = value
    if cookie_file:
        cookie_text = Path(cookie_file).expanduser().read_text(encoding="utf-8").strip()
        if cookie_text:
            headers["Cookie"] = cookie_text
    return headers


def redact_url(url: str) -> str:
    parsed = urlparse(url)
    query_pairs = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() in SENSITIVE_QUERY_KEYS:
            query_pairs.append((key, "<redacted>"))
        else:
            query_pairs.append((key, value))
    return urlunparse(parsed._replace(query=urlencode(query_pairs, doseq=True)))


def sanitize_snippet(body: str) -> str:
    collapsed = re.sub(r"\s+", " ", body).strip()
    return collapsed[:MAX_SNIPPET_CHARS]


def safe_content_type(headers: Any) -> str:
    content_type = ""
    if headers:
        content_type = headers.get("Content-Type", "")
    return content_type.split(";")[0].strip().lower()


def fetch_url(
    url: str,
    *,
    method: str,
    headers: dict[str, str],
    timeout: int,
    data: bytes | None = None,
) -> HttpObservation:
    opener = build_opener()
    request = Request(url=url, method=method, headers=headers, data=data)
    try:
        with opener.open(request, timeout=timeout) as response:
            raw_body = response.read(MAX_BODY_BYTES)
            decoded_body = raw_body.decode("utf-8", errors="replace")
            return HttpObservation(
                request_url=redact_url(url),
                final_url=redact_url(response.geturl()),
                method=method,
                status=response.getcode(),
                error=None,
                content_type=safe_content_type(response.headers),
                body_snippet=sanitize_snippet(decoded_body),
            )
    except HTTPError as error:
        raw_body = error.read(MAX_BODY_BYTES) if error.fp else b""
        decoded_body = raw_body.decode("utf-8", errors="replace")
        return HttpObservation(
            request_url=redact_url(url),
            final_url=redact_url(error.geturl()),
            method=method,
            status=error.code,
            error=str(error),
            content_type=safe_content_type(error.headers),
            body_snippet=sanitize_snippet(decoded_body),
        )
    except URLError as error:
        return HttpObservation(
            request_url=redact_url(url),
            final_url=redact_url(url),
            method=method,
            status=None,
            error=str(error.reason),
            content_type="",
            body_snippet="",
        )


def discover_surface(base_url: str, observation: HttpObservation) -> tuple[list[str], list[DiscoveredForm]]:
    if observation.content_type != "text/html" or not observation.body_snippet:
        return [], []
    parser = DiscoveryParser(base_url)
    parser.feed(observation.body_snippet)
    return parser.links, parser.forms


def get_query_params(url: str) -> dict[str, str]:
    return {key: value for key, value in parse_qsl(urlparse(url).query, keep_blank_values=True)}


def mutate_url(url: str, param_name: str, value: str) -> str:
    parsed = urlparse(url)
    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    replaced = False
    new_pairs = []
    for key, existing_value in query_pairs:
        if key == param_name:
            new_pairs.append((key, value))
            replaced = True
        else:
            new_pairs.append((key, existing_value))
    if not replaced:
        new_pairs.append((param_name, value))
    return urlunparse(parsed._replace(query=urlencode(new_pairs, doseq=True)))


def confidence_label(score: int) -> str:
    mapping = {1: "low", 2: "low", 3: "medium", 4: "high", 5: "high"}
    return mapping.get(score, "low")


def build_finding(
    *,
    tc_id: str,
    check_id: str,
    title: str,
    severity: str,
    confidence: int,
    verdict: str,
    evidence: dict[str, Any],
    recommendation: str,
) -> dict[str, Any]:
    return {
        "id": f"{tc_id.lower()}-{check_id}-{uuid.uuid4().hex[:8]}",
        "tc_id": tc_id,
        "tc_title": CASE_METADATA[tc_id]["title"],
        "check_id": check_id,
        "title": title,
        "severity": severity,
        "confidence": confidence,
        "confidence_label": confidence_label(confidence),
        "verdict": verdict,
        "detection_mode": CASE_METADATA[tc_id]["detection_mode"],
        "evidence": evidence,
        "recommendation": recommendation,
    }


def build_probe_result(
    *,
    tc_id: str,
    check_id: str,
    execution_backend: str,
    request_url: str,
    method: str,
    result: str,
    path: str = "",
    parameter: str = "",
    probe: str = "",
    note: str = "",
    observation: HttpObservation | None = None,
) -> dict[str, Any]:
    request_payload: dict[str, Any] = {"url": request_url, "method": method}
    if path:
        request_payload["path"] = path
    if parameter:
        request_payload["parameter"] = parameter
    if probe:
        request_payload["probe"] = probe

    response_payload = {
        "final_url": "",
        "status": None,
        "error": None,
        "content_type": "",
        "body_snippet": "",
    }
    if observation is not None:
        response_payload = {
            "final_url": observation.final_url,
            "status": observation.status,
            "error": observation.error,
            "content_type": observation.content_type,
            "body_snippet": observation.body_snippet,
        }

    payload = {
        "tc_id": tc_id,
        "check_id": check_id,
        "execution_backend": execution_backend,
        "request": request_payload,
        "response": response_payload,
        "result": result,
    }
    if note:
        payload["note"] = note
    return payload


def dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    deduped: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        deduped.append(value)
    return deduped


def prepared_run_from_dir(run_dir: str | Path) -> PreparedRun:
    candidate = Path(run_dir).expanduser()
    if not candidate.is_absolute():
        candidate = (WORKSPACE_ROOT / candidate).resolve()
    if not candidate.exists() or not candidate.is_dir():
        emit({"error": f"run-dir does not exist: {candidate}"}, 2)
    return PreparedRun(
        workspace_name=candidate.name,
        run_dir=candidate,
        request_path=candidate / "request.json",
        plan_path=candidate / "probe-plan.json",
        browser_plan_path=candidate / "browser-probe-plan.json",
        browser_results_template_path=candidate / "browser-results-template.json",
        probe_results_path=candidate / "probe-results.json",
        command_path=candidate / "recommended-command.txt",
        checklist_path=candidate / "review-checklist.txt",
        summary_path=candidate / "review-summary.json",
        findings_path=candidate / "normalized-findings.json",
        case_summary_path=candidate / "case-summary.json",
    )


def load_run_request_args(prepared: PreparedRun) -> argparse.Namespace:
    if not prepared.request_path.exists():
        emit({"error": f"missing request.json in run-dir: {prepared.request_path}"}, 2)
    request_payload = json.loads(prepared.request_path.read_text(encoding="utf-8"))
    if not isinstance(request_payload, dict):
        emit({"error": f"invalid request.json in run-dir: {prepared.request_path}"}, 2)
    return argparse.Namespace(
        command="run",
        target_url=request_payload.get("target_url", ""),
        environment=request_payload.get("environment", ""),
        approval_id=request_payload.get("approval_id", ""),
        scan_mode=request_payload.get("scan_mode", "observe-only"),
        execution_backend=request_payload.get("execution_backend", "http-client"),
        profile=request_payload.get("profile", DEFAULT_PROFILE),
        case_selection_mode=request_payload.get("case_selection_mode", f"profile:{DEFAULT_PROFILE}"),
        cases=list(request_payload.get("cases", [])),
        headers_file=None,
        cookie_file=None,
        static_target=request_payload.get("static_target", "") or None,
        timeout=int(request_payload.get("timeout", 10)),
        enable_upload_probes=bool(request_payload.get("enable_upload_probes", False)),
        workspace_name=prepared.workspace_name,
    )


def load_browser_observations(browser_results_file: str) -> tuple[Path, list[BrowserObservation]]:
    candidate = Path(browser_results_file).expanduser()
    if not candidate.is_absolute():
        candidate = (WORKSPACE_ROOT / candidate).resolve()
    if not candidate.exists() or not candidate.is_file():
        emit({"error": f"browser-results-file does not exist: {candidate}"}, 2)

    payload = json.loads(candidate.read_text(encoding="utf-8"))
    raw_items: Any = payload
    if isinstance(payload, dict):
        for key in ("results", "observations", "probe_results"):
            if key in payload:
                raw_items = payload[key]
                break
    if not isinstance(raw_items, list):
        emit({"error": "browser-results-file must be a JSON array or an object with a results array"}, 2)

    observations: list[BrowserObservation] = []
    for index, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            emit({"error": f"browser-results-file item {index} must be an object"}, 2)
        tc_id = str(item.get("tc_id", "")).strip()
        if tc_id not in CASE_CHOICES:
            emit({"error": f"browser-results-file item {index} has unsupported tc_id: {tc_id}"}, 2)
        request_url_raw = str(item.get("request_url") or item.get("url") or "").strip()
        if not request_url_raw:
            emit({"error": f"browser-results-file item {index} must include request_url or url"}, 2)
        method = str(item.get("method", "GET") or "GET").upper()
        status_raw = item.get("status")
        status: int | None = None
        if status_raw not in (None, ""):
            try:
                status = int(status_raw)
            except (TypeError, ValueError):
                emit({"error": f"browser-results-file item {index} has invalid status: {status_raw}"}, 2)
        content_type = safe_content_type({"Content-Type": str(item.get("content_type", ""))})
        response = HttpObservation(
            request_url=redact_url(request_url_raw),
            final_url=redact_url(str(item.get("final_url") or request_url_raw)),
            method=method,
            status=status,
            error=str(item.get("error")) if item.get("error") not in (None, "") else None,
            content_type=content_type,
            body_snippet=sanitize_snippet(str(item.get("body_snippet", ""))),
        )
        observations.append(
            BrowserObservation(
                tc_id=tc_id,
                request_url=redact_url(request_url_raw),
                method=method,
                path=str(item.get("path", "")),
                parameter=str(item.get("parameter", "")),
                probe=str(item.get("probe", "")),
                result=str(item.get("result", "")),
                note=str(item.get("note", "")),
                response=response,
            )
        )
    return candidate, observations


def matching_probe_result_index(
    probe_results: list[dict[str, Any]], browser_observation: BrowserObservation
) -> tuple[int | None, str | None]:
    matches: list[int] = []
    for index, probe_result in enumerate(probe_results):
        if probe_result.get("tc_id") != browser_observation.tc_id:
            continue
        request = probe_result.get("request", {})
        if request.get("url") != browser_observation.request_url:
            continue
        if str(request.get("method", "")).upper() != browser_observation.method:
            continue
        if browser_observation.path and request.get("path", "") != browser_observation.path:
            continue
        if browser_observation.parameter and request.get("parameter", "") != browser_observation.parameter:
            continue
        if browser_observation.probe and request.get("probe", "") != browser_observation.probe:
            continue
        matches.append(index)
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, "ambiguous_match"
    return None, "no_matching_probe_result"


def resolved_browser_result(
    existing_probe_result: dict[str, Any], browser_observation: BrowserObservation
) -> tuple[str, str]:
    if browser_observation.result:
        return browser_observation.result, browser_observation.note

    request = existing_probe_result.get("request", {})
    path = request.get("path", browser_observation.path)
    if browser_observation.tc_id == "TC-01":
        is_confirmed, semantic_note = swagger_exposure_signal(path, browser_observation.response)
        return ("confirmed_exposure" if is_confirmed else "no_exposure_signal"), semantic_note
    if browser_observation.tc_id == "TC-02":
        is_confirmed, semantic_note = actuator_exposure_signal(path, browser_observation.response)
        return ("confirmed_exposure" if is_confirmed else "no_exposure_signal"), semantic_note
    if browser_observation.tc_id == "TC-03":
        emit(
            {
                "error": "browser-results-file items for TC-03 must include an explicit result such as candidate_reflection, escaped_reflection_control, or no_reflection_signal"
            },
            2,
        )
    return "no_exposure_signal", browser_observation.note


def merge_browser_observations(
    probe_results: list[dict[str, Any]], browser_observations: list[BrowserObservation]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    merged_probe_results = json.loads(json.dumps(probe_results))
    matched = 0
    unmatched: list[str] = []
    tc03_placeholder_indexes = [
        index
        for index, probe_result in enumerate(merged_probe_results)
        if probe_result.get("tc_id") == "TC-03"
        and probe_result.get("result") == "pending_browser_confirmation"
        and probe_result.get("request", {}).get("parameter") == "runtime-surface"
    ]

    for browser_observation in browser_observations:
        probe_index, error_reason = matching_probe_result_index(merged_probe_results, browser_observation)
        if probe_index is None:
            if browser_observation.tc_id != "TC-03":
                unmatched.append(
                    f"{browser_observation.tc_id} {browser_observation.method} {browser_observation.request_url} ({error_reason})"
                )
                continue
            result_name, note = resolved_browser_result({}, browser_observation)
            tc03_probe_result = build_probe_result(
                tc_id="TC-03",
                check_id="xss-reflection",
                execution_backend="browser-assisted",
                request_url=browser_observation.request_url,
                method=browser_observation.method,
                parameter=browser_observation.parameter or "runtime-surface",
                probe=browser_observation.probe or "inert-reflection-marker",
                observation=browser_observation.response,
                result=result_name,
                note=note,
            )
            if tc03_placeholder_indexes:
                merged_probe_results[tc03_placeholder_indexes.pop(0)] = tc03_probe_result
            else:
                merged_probe_results.append(tc03_probe_result)
            matched += 1
            continue

        matched += 1
        current_probe_result = merged_probe_results[probe_index]
        result_name, note = resolved_browser_result(current_probe_result, browser_observation)
        current_probe_result["response"] = {
            "final_url": browser_observation.response.final_url,
            "status": browser_observation.response.status,
            "error": browser_observation.response.error,
            "content_type": browser_observation.response.content_type,
            "body_snippet": browser_observation.response.body_snippet,
        }
        current_probe_result["result"] = result_name
        if note:
            current_probe_result["note"] = note
        else:
            current_probe_result.pop("note", None)

    return merged_probe_results, {"matched": matched, "unmatched": unmatched}


def build_browser_results_template(probe_results: list[dict[str, Any]]) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    for probe_result in probe_results:
        if probe_result.get("execution_backend") != "browser-assisted":
            continue
        if probe_result.get("result") not in BROWSER_PENDING_RESULTS:
            continue

        request = probe_result.get("request", {})
        if probe_result.get("tc_id") == "TC-03" and request.get("parameter") == "runtime-surface":
            results.extend(build_xss_browser_results_scaffold(request.get("url", ""), request.get("probe", "")))
            continue

        item: dict[str, Any] = {
            "tc_id": probe_result.get("tc_id", ""),
            "request_url": request.get("url", ""),
            "method": request.get("method", "GET"),
            "status": "",
            "final_url": request.get("url", ""),
            "content_type": "",
            "body_snippet": "",
            "result": "",
            "note": "",
        }
        if request.get("path"):
            item["path"] = request["path"]
        if request.get("parameter"):
            item["parameter"] = request["parameter"]
        if request.get("probe"):
            item["probe"] = request["probe"]
        results.append(item)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runner": RUNNER_NAME,
        "workflow": "browser-assisted-finalization",
        "instructions": [
            "Fill one result object per pending browser probe.",
            "For TC-01 and TC-02, prefer leaving result blank and provide status, final_url, content_type, and a short body_snippet so finalize-browser can apply semantic confirmation.",
            "For TC-03 browser scaffold entries, replace method and parameter with the concrete browser interaction you exercised and provide an explicit result such as candidate_reflection, escaped_reflection_control, or no_reflection_signal.",
        ],
        "results": results,
    }


def build_xss_browser_results_scaffold(request_url: str, probe: str) -> list[dict[str, Any]]:
    result_choices = ["candidate_reflection", "escaped_reflection_control", "no_reflection_signal"]
    return [
        {
            "tc_id": "TC-03",
            "request_url": request_url,
            "method": "GET",
            "parameter": "",
            "probe": probe or "inert-reflection-marker",
            "status": "",
            "final_url": request_url,
            "content_type": "",
            "body_snippet": "",
            "result": "",
            "note": "Record the actual query parameter name and where the marker appears after client-side rendering, if visible.",
            "transport_hint": "query",
            "operation_chain": "navigate or submit a visible query/search/filter surface and inspect rendered UI text",
            "allowed_results": result_choices,
        },
        {
            "tc_id": "TC-03",
            "request_url": request_url,
            "method": "POST",
            "parameter": "",
            "probe": probe or "inert-reflection-marker",
            "status": "",
            "final_url": request_url,
            "content_type": "",
            "body_snippet": "",
            "result": "",
            "note": "Record the actual form field name and the rendered confirmation, toast, detail pane, or list item where the marker appears.",
            "transport_hint": "form",
            "operation_chain": "open form -> place inert marker in one visible field -> submit -> inspect rendered response",
            "allowed_results": result_choices,
        },
        {
            "tc_id": "TC-03",
            "request_url": request_url,
            "method": "POST",
            "parameter": "",
            "probe": probe or "inert-reflection-marker",
            "status": "",
            "final_url": request_url,
            "content_type": "",
            "body_snippet": "",
            "result": "",
            "note": "Use this only when the UI naturally triggers a JSON-backed flow and record the concrete field name plus the DOM-visible location of any marker.",
            "transport_hint": "json",
            "operation_chain": "trigger a UI-backed JSON submit flow -> inspect rendered UI after completion",
            "allowed_results": result_choices,
        },
    ]


def browser_findings_from_probe_results(probe_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for probe_result in probe_results:
        if probe_result.get("execution_backend") != "browser-assisted":
            continue
        request = probe_result.get("request", {})
        response = probe_result.get("response", {})
        tc_id = probe_result.get("tc_id")
        result_name = probe_result.get("result")
        if tc_id == "TC-01" and result_name == "confirmed_exposure":
            path = request.get("path", "")
            findings.append(
                build_finding(
                    tc_id="TC-01",
                    check_id="swagger-openapi",
                    title=f"Swagger/OpenAPI endpoint exposed without authentication: {path}",
                    severity="medium",
                    confidence=4,
                    verdict="confirmed",
                    evidence={
                        "url": response.get("final_url", request.get("url", "")),
                        "probed_url": request.get("url", ""),
                        "status": response.get("status"),
                        "content_type": response.get("content_type", ""),
                        "semantic_match": probe_result.get("note", ""),
                        "body_snippet": response.get("body_snippet", ""),
                    },
                    recommendation="Restrict Swagger/OpenAPI routes with authentication, authorization, or environment-based disablement.",
                )
            )
        elif tc_id == "TC-02" and result_name == "confirmed_exposure":
            path = request.get("path", "")
            severity = "high" if path in HIGH_RISK_ACTUATOR_PATHS else "medium"
            findings.append(
                build_finding(
                    tc_id="TC-02",
                    check_id="actuator-exposure",
                    title=f"Actuator endpoint exposed without authentication: {path}",
                    severity=severity,
                    confidence=4,
                    verdict="confirmed",
                    evidence={
                        "url": response.get("final_url", request.get("url", "")),
                        "probed_url": request.get("url", ""),
                        "status": response.get("status"),
                        "content_type": response.get("content_type", ""),
                        "semantic_match": probe_result.get("note", ""),
                        "body_snippet": response.get("body_snippet", ""),
                    },
                    recommendation="Restrict Actuator routes with authentication, authorization, or management-network isolation.",
                )
            )
        elif tc_id == "TC-03" and result_name == "candidate_reflection":
            findings.append(
                build_finding(
                    tc_id="TC-03",
                    check_id="xss-reflection",
                    title=f"Reflected input candidate for parameter '{request.get('parameter', '')}'",
                    severity="medium",
                    confidence=3,
                    verdict="candidate",
                    evidence={
                        "url": response.get("final_url", request.get("url", "")),
                        "parameter": request.get("parameter", ""),
                        "method": request.get("method", ""),
                        "reflection": probe_result.get("note", "browser"),
                        "body_snippet": response.get("body_snippet", ""),
                    },
                    recommendation="Apply contextual output encoding and input validation for reflected parameters.",
                )
            )
        elif tc_id == "TC-03" and result_name == "escaped_reflection_control":
            findings.append(
                build_finding(
                    tc_id="TC-03",
                    check_id="xss-reflection",
                    title=f"Reflected parameter '{request.get('parameter', '')}' appears escaped",
                    severity="info",
                    confidence=2,
                    verdict="control-observed",
                    evidence={
                        "url": response.get("final_url", request.get("url", "")),
                        "parameter": request.get("parameter", ""),
                        "method": request.get("method", ""),
                        "reflection": probe_result.get("note", "browser"),
                    },
                    recommendation="Keep contextual encoding enabled and verify this behavior in templates and client-side rendering.",
                )
            )
    return findings


def count_pending_browser_probes(probe_results: list[dict[str, Any]], selected_cases: list[str]) -> int:
    return sum(
        1
        for probe_result in probe_results
        if probe_result.get("tc_id") in selected_cases
        and probe_result.get("execution_backend") == "browser-assisted"
        and probe_result.get("result") in BROWSER_PENDING_RESULTS
    )


def browser_pending_probe_results(args: argparse.Namespace, payload_catalog: dict[str, list[str]]) -> list[dict[str, Any]]:
    probe_results: list[dict[str, Any]] = []

    if "TC-01" in args.cases:
        for path in payload_catalog["swagger_paths"]:
            for candidate_url in candidate_probe_urls(args.target_url, path):
                probe_results.append(
                    build_probe_result(
                        tc_id="TC-01",
                        check_id="swagger-openapi",
                        execution_backend=args.execution_backend,
                        request_url=redact_url(candidate_url),
                        method="GET",
                        path=path,
                        result="pending_browser_execution",
                    )
                )

    if "TC-02" in args.cases:
        for path in payload_catalog["actuator_paths"]:
            for candidate_url in candidate_probe_urls(args.target_url, path):
                probe_results.append(
                    build_probe_result(
                        tc_id="TC-02",
                        check_id="actuator-exposure",
                        execution_backend=args.execution_backend,
                        request_url=redact_url(candidate_url),
                        method="GET",
                        path=path,
                        result="pending_browser_execution",
                    )
                )

    if "TC-03" in args.cases:
        probe_results.append(
            build_probe_result(
                tc_id="TC-03",
                check_id="xss-reflection",
                execution_backend=args.execution_backend,
                request_url=redact_url(args.target_url),
                method="GET",
                result="manual_browser_review_required",
                note="Browser-assisted phase1 does not yet automate XSS reflection validation.",
            )
        )

    if "TC-03" in args.cases:
        probe_results.append(
            build_probe_result(
                tc_id="TC-03",
                check_id="xss-reflection",
                execution_backend=args.execution_backend,
                request_url=redact_url(args.target_url),
                method="BROWSER",
                parameter="runtime-surface",
                probe="inert-reflection-marker",
                result="pending_browser_confirmation",
                note="Follow browser-probe-plan.json for visible query, form POST, and JSON POST confirmation.",
            )
        )

    return probe_results


def candidate_probe_urls(base_url: str, path: str) -> list[str]:
    parsed_base = urlparse(base_url)
    origin = f"{parsed_base.scheme}://{parsed_base.netloc}"
    normalized_path = path.lstrip("/")
    candidates: list[str] = []

    root_candidate = urljoin(origin + "/", normalized_path)
    candidates.append(root_candidate)

    base_path = parsed_base.path.rstrip("/")
    if base_path and base_path != "/":
        prefixed_candidate = urljoin(origin + "/", f"{base_path.lstrip('/')}/{normalized_path}")
        if prefixed_candidate not in candidates:
            candidates.append(prefixed_candidate)

    return candidates


def has_semantic_hint(text: str, hints: Iterable[str]) -> bool:
    lowered = text.lower()
    return any(hint.lower() in lowered for hint in hints)


def has_browser_visible_openapi_ui_signature(text: str) -> bool:
    lowered = text.lower()
    if "authorize" not in lowered:
        return False
    if not has_semantic_hint(lowered, BROWSER_VISIBLE_OPENAPI_UI_HINTS):
        return False
    return bool(re.search(r"\b(get|post|put|delete|patch|options|head)\s+/", lowered))


def is_json_content_type(content_type: str) -> bool:
    return content_type == "application/json" or content_type.endswith("+json")


def is_yaml_content_type(content_type: str) -> bool:
    return "yaml" in content_type or "yml" in content_type


def is_html_content_type(content_type: str) -> bool:
    return content_type in {"text/html", "application/xhtml+xml"}


def swagger_exposure_signal(path: str, observation: HttpObservation) -> tuple[bool, str]:
    if observation.status != 200:
        return False, "status_not_200"
    if is_html_content_type(observation.content_type) and has_semantic_hint(observation.body_snippet, SWAGGER_UI_HINTS):
        return True, "swagger_ui_signature"
    if is_html_content_type(observation.content_type) and has_browser_visible_openapi_ui_signature(observation.body_snippet):
        return True, "browser_visible_openapi_ui_signature"
    if (
        is_json_content_type(observation.content_type)
        or is_yaml_content_type(observation.content_type)
        or observation.content_type == "text/plain"
    ) and has_semantic_hint(observation.body_snippet, OPENAPI_DOCUMENT_HINTS):
        return True, "openapi_document_signature"
    return False, f"http_200_without_swagger_signature:{path}"


def actuator_exposure_signal(path: str, observation: HttpObservation) -> tuple[bool, str]:
    if observation.status != 200:
        return False, "status_not_200"

    endpoint_name = path.rsplit("/", 1)[-1].lower()
    if endpoint_name == "prometheus":
        if observation.content_type == "text/plain" and has_semantic_hint(observation.body_snippet, ACTUATOR_PROMETHEUS_HINTS):
            return True, "prometheus_signature"
        return False, "http_200_without_prometheus_signature"

    if endpoint_name == "heapdump":
        if observation.content_type in ACTUATOR_BINARY_CONTENT_TYPES or has_semantic_hint(
            observation.body_snippet, ("java profile", "hprof")
        ):
            return True, "heapdump_signature"
        return False, "http_200_without_heapdump_signature"

    if endpoint_name == "logfile":
        if observation.content_type in {"text/plain", "application/octet-stream"} and observation.body_snippet.strip():
            return True, "logfile_signature"
        return False, "http_200_without_logfile_signature"

    if not is_json_content_type(observation.content_type):
        return False, "http_200_non_json_actuator_response"

    endpoint_hints = ACTUATOR_JSON_SIGNATURE_HINTS.get(endpoint_name, ())
    if endpoint_hints and has_semantic_hint(observation.body_snippet, endpoint_hints):
        return True, f"actuator_json_signature:{endpoint_name}"
    if endpoint_name == "info" and observation.body_snippet.strip().startswith("{"):
        return True, "actuator_info_json_object"
    if has_semantic_hint(observation.body_snippet, ACTUATOR_GENERIC_JSON_HINTS):
        return True, f"generic_actuator_json_signature:{endpoint_name}"
    return False, f"http_200_without_actuator_signature:{endpoint_name}"


def run_swagger_checks(
    base_url: str,
    headers: dict[str, str],
    timeout: int,
    payload_catalog: dict[str, list[str]],
    probe_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in payload_catalog["swagger_paths"]:
        for candidate_url in candidate_probe_urls(base_url, path):
            observation = fetch_url(candidate_url, method="GET", headers=headers, timeout=timeout)
            is_confirmed, semantic_note = swagger_exposure_signal(path, observation)
            probe_results.append(
                build_probe_result(
                    tc_id="TC-01",
                    check_id="swagger-openapi",
                    execution_backend="http-client",
                    request_url=observation.request_url,
                    method="GET",
                    path=path,
                    observation=observation,
                    result="confirmed_exposure" if is_confirmed else "no_exposure_signal",
                    note=semantic_note if observation.status == 200 else "",
                )
            )
            if not is_confirmed:
                continue
            findings.append(
                build_finding(
                    tc_id="TC-01",
                    check_id="swagger-openapi",
                    title=f"Swagger/OpenAPI endpoint exposed without authentication: {path}",
                    severity="medium",
                    confidence=4,
                    verdict="confirmed",
                    evidence={
                        "url": observation.final_url,
                        "probed_url": observation.request_url,
                        "status": observation.status,
                        "content_type": observation.content_type,
                        "semantic_match": semantic_note,
                        "body_snippet": observation.body_snippet,
                    },
                    recommendation="Restrict Swagger/OpenAPI routes with authentication, authorization, or environment-based disablement.",
                )
            )
    return findings


def run_actuator_checks(
    base_url: str,
    headers: dict[str, str],
    timeout: int,
    payload_catalog: dict[str, list[str]],
    probe_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path in payload_catalog["actuator_paths"]:
        for candidate_url in candidate_probe_urls(base_url, path):
            observation = fetch_url(candidate_url, method="GET", headers=headers, timeout=timeout)
            is_confirmed, semantic_note = actuator_exposure_signal(path, observation)
            probe_results.append(
                build_probe_result(
                    tc_id="TC-02",
                    check_id="actuator-exposure",
                    execution_backend="http-client",
                    request_url=observation.request_url,
                    method="GET",
                    path=path,
                    observation=observation,
                    result="confirmed_exposure" if is_confirmed else "no_exposure_signal",
                    note=semantic_note if observation.status == 200 else "",
                )
            )
            if not is_confirmed:
                continue
            severity = "high" if path in HIGH_RISK_ACTUATOR_PATHS else "medium"
            findings.append(
                build_finding(
                    tc_id="TC-02",
                    check_id="actuator-exposure",
                    title=f"Actuator endpoint exposed without authentication: {path}",
                    severity=severity,
                    confidence=4,
                    verdict="confirmed",
                    evidence={
                        "url": observation.final_url,
                        "probed_url": observation.request_url,
                        "status": observation.status,
                        "content_type": observation.content_type,
                        "semantic_match": semantic_note,
                        "body_snippet": observation.body_snippet,
                    },
                    recommendation="Restrict Actuator routes with authentication, authorization, or management-network isolation.",
                )
            )
    return findings


def run_sensitive_query_checks(target_url: str, links: list[str], forms: list[DiscoveredForm]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seen_urls = [target_url, *links]
    for url in seen_urls:
        params = get_query_params(url)
        sensitive_keys = sorted(key for key in params if key.lower() in SENSITIVE_QUERY_KEYS)
        if sensitive_keys:
            findings.append(
                build_finding(
                    tc_id="TC-08",
                    check_id="sensitive-query",
                    title="Sensitive-looking parameters found in URL query string",
                    severity="medium",
                    confidence=4,
                    verdict="candidate",
                    evidence={"url": redact_url(url), "keys": sensitive_keys},
                    recommendation="Move secrets or session data out of URL query strings and into protected headers or bodies.",
                )
            )
    for form in forms:
        if form.method != "get":
            continue
        sensitive_inputs = sorted(
            input_field.name for input_field in form.inputs if input_field.name.lower() in SENSITIVE_QUERY_KEYS
        )
        if sensitive_inputs:
            findings.append(
                build_finding(
                    tc_id="TC-08",
                    check_id="sensitive-query",
                    title="GET form contains sensitive-looking field names",
                    severity="medium",
                    confidence=4,
                    verdict="candidate",
                    evidence={"form_action": redact_url(form.action), "method": form.method, "fields": sensitive_inputs},
                    recommendation="Do not submit sensitive values through GET forms. Use POST and keep credentials out of URLs.",
                )
            )
    return findings


def candidate_param_urls(target_url: str, links: list[str], forms: list[DiscoveredForm]) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    for url in [target_url, *links]:
        for key in get_query_params(url):
            candidates.append((url, key))
    for form in forms:
        if form.method != "get":
            continue
        for input_field in form.inputs:
            if input_field.field_type in {"submit", "button", "file"}:
                continue
            candidates.append((form.action, input_field.name))
    deduped: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for candidate in candidates:
        if candidate not in seen:
            seen.add(candidate)
            deduped.append(candidate)
    return deduped


def xss_probe_targets(target_url: str, links: list[str], forms: list[DiscoveredForm]) -> list[XssProbeTarget]:
    candidates: list[XssProbeTarget] = []
    for url in [target_url, *links]:
        for key in get_query_params(url):
            candidates.append(XssProbeTarget(url=url, method="GET", parameter=key, transport="query"))
    for form in forms:
        serializable_inputs = [field for field in form.inputs if field.field_type not in {"submit", "button", "file"}]
        if not serializable_inputs:
            continue
        fields = tuple((field.name, field.value) for field in serializable_inputs)
        transport = "query"
        if form.method == "post":
            transport = "json" if "json" in form.enctype else "form"
        for input_field in serializable_inputs:
            candidates.append(
                XssProbeTarget(
                    url=form.action,
                    method=form.method.upper(),
                    parameter=input_field.name,
                    transport=transport,
                    fields=fields,
                )
            )
    deduped: list[XssProbeTarget] = []
    seen: set[XssProbeTarget] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        deduped.append(candidate)
    return deduped


def build_xss_probe_request(target: XssProbeTarget, probe_value: str) -> tuple[str, str, dict[str, str], bytes | None]:
    if target.transport == "query":
        request_url = target.url
        for field_name, field_value in target.fields:
            request_url = mutate_url(request_url, field_name, field_value)
        request_url = mutate_url(request_url, target.parameter, probe_value)
        return request_url, "GET", {}, None

    payload_fields = {field_name: field_value for field_name, field_value in target.fields}
    payload_fields[target.parameter] = probe_value
    if target.transport == "json":
        return (
            target.url,
            target.method,
            {"Content-Type": "application/json"},
            json.dumps(payload_fields, ensure_ascii=False).encode("utf-8"),
        )
    return (
        target.url,
        target.method,
        {"Content-Type": "application/x-www-form-urlencoded"},
        urlencode(payload_fields, doseq=True).encode("utf-8"),
    )


def classify_reflection_result(body: str, probe: str) -> tuple[str, str]:
    escaped_html = probe.replace("<", "&lt;").replace(">", "&gt;")
    escaped_json = probe.replace("<", "\\u003c").replace(">", "\\u003e")
    escaped_json_upper = probe.replace("<", "\\u003C").replace(">", "\\u003E")
    if probe in body:
        return "candidate_reflection", "raw"
    if escaped_html in body:
        return "escaped_reflection_control", "escaped_html"
    if escaped_json in body or escaped_json_upper in body:
        return "escaped_reflection_control", "escaped_json"
    return "no_reflection_signal", "none"


def run_xss_reflection_checks(
    target_url: str,
    links: list[str],
    forms: list[DiscoveredForm],
    headers: dict[str, str],
    timeout: int,
    scan_mode: str,
    probe_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if scan_mode != "safe-validation":
        return []
    findings: list[dict[str, Any]] = []
    probe = f"BBA_XSS_PROBE_{uuid.uuid4().hex[:6]}<bba>"
    for target in xss_probe_targets(target_url, links, forms):
        key = target.parameter
        if key.lower() not in REFLECTION_PARAM_HINTS and key.lower() not in SENSITIVE_QUERY_KEYS:
            continue
        request_url, method, extra_headers, data = build_xss_probe_request(target, probe)
        request_headers = dict(headers)
        request_headers.update(extra_headers)
        observation = fetch_url(request_url, method=method, headers=request_headers, timeout=timeout, data=data)
        body = observation.body_snippet
        result, reflection = classify_reflection_result(body, probe)
        probe_results.append(
            build_probe_result(
                tc_id="TC-03",
                check_id="xss-reflection",
                execution_backend="http-client",
                request_url=observation.request_url,
                method=method,
                parameter=key,
                probe="inert-reflection-marker",
                observation=observation,
                result=result,
                note=f"body_transport={target.transport}",
            )
        )
        if result == "candidate_reflection":
            findings.append(
                build_finding(
                    tc_id="TC-03",
                    check_id="xss-reflection",
                    title=f"Reflected input candidate for parameter '{key}'",
                    severity="medium",
                    confidence=3,
                    verdict="candidate",
                    evidence={
                        "url": observation.final_url,
                        "parameter": key,
                        "method": method,
                        "transport": target.transport,
                        "reflection": reflection,
                        "body_snippet": body,
                    },
                    recommendation="Apply contextual output encoding and input validation for reflected parameters.",
                )
            )
        elif result == "escaped_reflection_control":
            findings.append(
                build_finding(
                    tc_id="TC-03",
                    check_id="xss-reflection",
                    title=f"Reflected parameter '{key}' appears escaped",
                    severity="info",
                    confidence=2,
                    verdict="control-observed",
                    evidence={
                        "url": observation.final_url,
                        "parameter": key,
                        "method": method,
                        "transport": target.transport,
                        "reflection": reflection,
                    },
                    recommendation="Keep contextual encoding enabled and verify this behavior in templates and client-side rendering.",
                )
            )
    return findings


def matches_any_pattern(text: str, patterns: tuple[str, ...]) -> str | None:
    for pattern in patterns:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return pattern
    return None


def run_injection_signature_checks(
    target_url: str,
    links: list[str],
    forms: list[DiscoveredForm],
    headers: dict[str, str],
    timeout: int,
    scan_mode: str,
) -> list[dict[str, Any]]:
    if scan_mode != "safe-validation":
        return []
    findings: list[dict[str, Any]] = []
    payloads = [("sql-delimiter", "'"), ("shell-delimiter", ";")]
    for url, key in candidate_param_urls(target_url, links, forms):
        for payload_kind, payload in payloads:
            observation = fetch_url(mutate_url(url, key, payload), method="GET", headers=headers, timeout=timeout)
            sql_pattern = matches_any_pattern(observation.body_snippet, SQL_ERROR_PATTERNS)
            command_pattern = matches_any_pattern(observation.body_snippet, COMMAND_ERROR_PATTERNS)
            if not sql_pattern and not command_pattern and observation.status not in {500, 502, 503}:
                continue
            if sql_pattern:
                findings.append(
                    build_finding(
                        tc_id="TC-05",
                        check_id="injection-signatures",
                        title=f"SQL error signature observed for parameter '{key}'",
                        severity="medium",
                        confidence=4,
                        verdict="candidate",
                        evidence={
                            "url": observation.final_url,
                            "parameter": key,
                            "probe": payload_kind,
                            "status": observation.status,
                            "matched_pattern": sql_pattern,
                            "body_snippet": observation.body_snippet,
                        },
                        recommendation="Review parameter handling for SQL query construction and enforce parameterized queries.",
                    )
                )
            elif command_pattern or payload == ";":
                findings.append(
                    build_finding(
                        tc_id="TC-05",
                        check_id="injection-signatures",
                        title=f"Command or shell parsing signature observed for parameter '{key}'",
                        severity="medium",
                        confidence=3,
                        verdict="candidate",
                        evidence={
                            "url": observation.final_url,
                            "parameter": key,
                            "probe": payload_kind,
                            "status": observation.status,
                            "matched_pattern": command_pattern or "server-error-after-shell-delimiter",
                            "body_snippet": observation.body_snippet,
                        },
                        recommendation="Review command execution paths and ensure strict allowlist validation without shell concatenation.",
                    )
                )
    return findings


def run_ssrf_checks(
    target_url: str,
    links: list[str],
    forms: list[DiscoveredForm],
    headers: dict[str, str],
    timeout: int,
    scan_mode: str,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    candidates = [candidate for candidate in candidate_param_urls(target_url, links, forms) if candidate[1].lower() in SSRF_PARAM_HINTS]
    for url, key in candidates:
        if scan_mode == "observe-only":
            findings.append(
                build_finding(
                    tc_id="TC-06",
                    check_id="ssrf-signatures",
                    title=f"Potential SSRF sink parameter discovered: '{key}'",
                    severity="info",
                    confidence=2,
                    verdict="candidate",
                    evidence={"url": redact_url(url), "parameter": key},
                    recommendation="Review server-side URL fetch validation and enforce protocol, host, and network allowlists.",
                )
            )
            continue
        probe_url = "http://127.0.0.1/"
        observation = fetch_url(mutate_url(url, key, probe_url), method="GET", headers=headers, timeout=timeout)
        block_pattern = matches_any_pattern(observation.body_snippet, SSRF_BLOCK_PATTERNS)
        fetch_pattern = matches_any_pattern(observation.body_snippet, SSRF_FETCH_PATTERNS)
        if block_pattern:
            findings.append(
                build_finding(
                    tc_id="TC-06",
                    check_id="ssrf-signatures",
                    title=f"SSRF control appears to block localhost for parameter '{key}'",
                    severity="info",
                    confidence=3,
                    verdict="control-observed",
                    evidence={
                        "url": observation.final_url,
                        "parameter": key,
                        "matched_pattern": block_pattern,
                        "body_snippet": observation.body_snippet,
                    },
                    recommendation="Keep SSRF protections in place and verify internal ranges, DNS rebinding, and redirect handling are also blocked.",
                )
            )
        elif fetch_pattern or observation.status in {500, 502, 504}:
            findings.append(
                build_finding(
                    tc_id="TC-06",
                    check_id="ssrf-signatures",
                    title=f"Potential SSRF fetch behavior observed for parameter '{key}'",
                    severity="medium",
                    confidence=3,
                    verdict="candidate",
                    evidence={
                        "url": observation.final_url,
                        "parameter": key,
                        "status": observation.status,
                        "matched_pattern": fetch_pattern or "server-error-after-localhost-probe",
                        "body_snippet": observation.body_snippet,
                    },
                    recommendation="Validate server-side fetch sinks with strict host, scheme, redirect, and private-network restrictions.",
                )
            )
    return findings


def encode_multipart(fields: dict[str, str], file_field_name: str, filename: str, content: bytes) -> tuple[bytes, str]:
    boundary = f"----SecurityScan{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode())
        chunks.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    chunks.append(f"--{boundary}\r\n".encode())
    chunks.append(
        (
            f'Content-Disposition: form-data; name="{file_field_name}"; filename="{filename}"\r\n'
            f"Content-Type: {mime_type}\r\n\r\n"
        ).encode()
    )
    chunks.append(content)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), boundary


def run_upload_checks(
    forms: list[DiscoveredForm],
    headers: dict[str, str],
    timeout: int,
    scan_mode: str,
    enable_upload_probes: bool,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    upload_forms = [form for form in forms if any(field.field_type == "file" for field in form.inputs)]
    for form in upload_forms:
        file_fields = [field.name for field in form.inputs if field.field_type == "file"]
        findings.append(
            build_finding(
                tc_id="TC-07",
                check_id="upload-discovery",
                title="File upload form discovered",
                severity="info",
                confidence=3,
                verdict="candidate",
                evidence={"action": redact_url(form.action), "method": form.method, "file_fields": file_fields},
                recommendation="Verify server-side file type, size, storage path, and execution restrictions for this upload endpoint.",
            )
        )
        if scan_mode != "safe-validation" or not enable_upload_probes or form.method != "post":
            continue
        file_field_name = file_fields[0]
        other_fields = {field.name: field.value for field in form.inputs if field.field_type not in {"file", "submit", "button"}}
        data, boundary = encode_multipart(other_fields, file_field_name, "security-probe.txt", UPLOAD_PROBE_CONTENT)
        upload_headers = dict(headers)
        upload_headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        observation = fetch_url(form.action, method="POST", headers=upload_headers, timeout=timeout, data=data)
        if observation.status in {200, 201, 202, 302}:
            findings.append(
                build_finding(
                    tc_id="TC-07",
                    check_id="upload-discovery",
                    title="Benign upload probe was accepted by the server",
                    severity="info",
                    confidence=2,
                    verdict="candidate",
                    evidence={
                        "action": observation.final_url,
                        "status": observation.status,
                        "body_snippet": observation.body_snippet,
                    },
                    recommendation="Manually verify server-side validation, storage location, and executable file handling for this upload endpoint.",
                )
            )
    return findings


def should_scan_static_file(path: Path) -> bool:
    if any(part.lower() in STATIC_SKIP_PARTS for part in path.parts):
        return False
    if path.name.lower().startswith("report") and path.suffix.lower() == ".json":
        return False
    if path.name.lower() in {"prepare.json", "final.json"}:
        return False
    if path.suffix.lower() in STATIC_INCLUDE_SUFFIXES:
        return True
    return path.name.lower().startswith(".env")


def iter_static_files(target: Path) -> Iterable[Path]:
    if target.is_file():
        if target.suffix.lower() in STATIC_INCLUDE_SUFFIXES or target.name.lower().startswith(".env"):
            yield target
        return
    for path in sorted(target.rglob("*")):
        if path.is_file() and should_scan_static_file(path):
            yield path


def relative_display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKSPACE_ROOT).as_posix())
    except ValueError:
        return str(path.resolve())


def looks_like_placeholder(value: str) -> bool:
    normalized = value.strip().lower()
    if not normalized:
        return True
    if any(token in normalized for token in PLACEHOLDER_TOKENS):
        return True
    if normalized.startswith("http://") or normalized.startswith("https://"):
        return True
    if len(set(normalized)) <= 2:
        return True
    return False


def run_static_secret_scan(static_target: str | None) -> tuple[list[dict[str, Any]], list[str]]:
    if not static_target:
        return [], ["TC-04 skipped because no static-target was provided"]

    candidate_path = Path(static_target).expanduser()
    if not candidate_path.is_absolute():
        candidate_path = (WORKSPACE_ROOT / candidate_path).resolve()
    if not candidate_path.exists():
        return [], [f"TC-04 static-target does not exist: {candidate_path}"]

    findings: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen: set[tuple[str, int, str]] = set()
    for path in iter_static_files(candidate_path):
        try:
            source_text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError as error:
            warnings.append(f"Failed to read static file {path}: {error}")
            continue
        if not source_text or "\x00" in source_text:
            continue
        for line_number, line in enumerate(source_text.splitlines(), start=1):
            for rule in STATIC_SECRET_RULES:
                match = rule.pattern.search(line)
                if not match:
                    continue
                value = match.groupdict().get("value", "").strip()
                if len(value) < rule.min_length or looks_like_placeholder(value):
                    continue
                dedupe_key = (relative_display_path(path), line_number, rule.rule_id)
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                findings.append(
                    build_finding(
                        tc_id="TC-04",
                        check_id="hardcoded-secret-static",
                        title=rule.title,
                        severity=rule.severity,
                        confidence=3,
                        verdict="candidate",
                        evidence={
                            "file_path": relative_display_path(path),
                            "line": line_number,
                            "rule_id": rule.rule_id,
                            "line_snippet": sanitize_snippet(line),
                        },
                        recommendation="Move the credential or secret into managed configuration or a secret store, then rotate any exposed value.",
                    )
                )
    return findings, warnings


def summarize_case(
    case_id: str, findings: list[dict[str, Any]], args: argparse.Namespace, probe_results: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    case_findings = [finding for finding in findings if finding["tc_id"] == case_id]
    verdict_counts: dict[str, int] = {}
    severity_counts: dict[str, int] = {}
    for finding in case_findings:
        verdict = finding.get("verdict", "candidate")
        severity = finding.get("severity", "info")
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
        severity_counts[severity] = severity_counts.get(severity, 0) + 1

    case_probe_results = [probe_result for probe_result in (probe_results or []) if probe_result.get("tc_id") == case_id]
    pending_browser_results = [
        probe_result for probe_result in case_probe_results if probe_result.get("result") in BROWSER_PENDING_RESULTS
    ]
    completed_browser_results = [
        probe_result for probe_result in case_probe_results if probe_result.get("result") not in BROWSER_PENDING_RESULTS
    ]

    state = "no_findings"
    if case_findings:
        state = "findings"
    elif case_id == "TC-04" and not args.static_target:
        state = "skipped"
    elif args.execution_backend == "browser-assisted" and pending_browser_results and completed_browser_results:
        state = "partially_reviewed"
    elif args.execution_backend == "browser-assisted" and pending_browser_results and case_id in BROWSER_ASSISTED_DYNAMIC_CASES:
        state = "deferred_to_browser"
    elif args.execution_backend == "browser-assisted" and pending_browser_results and case_id in ACTIVE_MUTATION_CASES:
        state = "manual_browser_review_required"
    elif args.execution_backend == "browser-assisted" and completed_browser_results:
        state = "no_findings"
    elif case_id in ACTIVE_MUTATION_CASES and args.scan_mode == "observe-only":
        state = "limited"

    return {
        "tc_id": case_id,
        "title": CASE_METADATA[case_id]["title"],
        "state": state,
        "finding_count": len(case_findings),
        "severity_counts": severity_counts,
        "verdict_counts": verdict_counts,
    }


def summarize_findings(
    args: argparse.Namespace,
    findings: list[dict[str, Any]],
    warnings: list[str],
    case_summary: list[dict[str, Any]],
) -> dict[str, Any]:
    severity_counts: dict[str, int] = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
    for finding in findings:
        severity = finding.get("severity", "info")
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
    return {
        "target_url": args.target_url,
        "environment": args.environment,
        "approval_id": args.approval_id,
        "scan_mode": args.scan_mode,
        "execution_backend": args.execution_backend,
        "profile": args.profile,
        "cases": args.cases,
        "static_target": args.static_target or "",
        "findings": len(findings),
        "severity_counts": severity_counts,
        "warnings": warnings,
        "case_summary": case_summary,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }


def do_prepare(args: argparse.Namespace) -> None:
    payload_catalog = load_payload_catalog()
    prepared = prepare_run_package(args, payload_catalog)
    emit(
        {
            "status": "prepared",
            "workspace_name": prepared.workspace_name,
            "run_dir": str(prepared.run_dir),
            "request_path": str(prepared.request_path),
            "plan_path": str(prepared.plan_path),
            "browser_probe_plan_path": str(prepared.browser_plan_path),
            "browser_results_template_path": str(prepared.browser_results_template_path),
            "probe_results_path": str(prepared.probe_results_path),
            "recommended_command_path": str(prepared.command_path),
            "review_checklist_path": str(prepared.checklist_path),
            "review_summary_path": str(prepared.summary_path),
            "normalized_findings_path": str(prepared.findings_path),
            "case_summary_path": str(prepared.case_summary_path),
            "warnings": prepared.warnings,
        }
    )


def do_run(args: argparse.Namespace) -> None:
    payload_catalog = load_payload_catalog()
    prepared = prepare_run_package(args, payload_catalog)
    warnings = list(prepared.warnings)

    if args.execution_backend == "browser-assisted":
        findings: list[dict[str, Any]] = []
        probe_results = browser_pending_probe_results(args, payload_catalog)
        prepared.browser_results_template_path.write_text(
            json.dumps(build_browser_results_template(probe_results), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        if "TC-04" in args.cases:
            static_findings, static_warnings = run_static_secret_scan(args.static_target)
            findings.extend(static_findings)
            warnings.extend(static_warnings)

        case_summary = [summarize_case(case_id, findings, args, probe_results) for case_id in args.cases]
        summary = summarize_findings(args, findings, warnings, case_summary)
        summary["status"] = "awaiting_browser_execution"
        summary["browser_probe_plan_path"] = str(prepared.browser_plan_path)
        summary["browser_results_template_path"] = str(prepared.browser_results_template_path)
        summary["probe_results_path"] = str(prepared.probe_results_path)
        prepared.findings_path.write_text(json.dumps(findings, indent=2, ensure_ascii=False), encoding="utf-8")
        prepared.probe_results_path.write_text(json.dumps(probe_results, indent=2, ensure_ascii=False), encoding="utf-8")
        prepared.case_summary_path.write_text(json.dumps(case_summary, indent=2, ensure_ascii=False), encoding="utf-8")
        prepared.summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

        emit(
            {
                "status": "awaiting-browser-execution",
                "workspace_name": prepared.workspace_name,
                "run_dir": str(prepared.run_dir),
                "browser_probe_plan_path": str(prepared.browser_plan_path),
                "browser_results_template_path": str(prepared.browser_results_template_path),
                "probe_results_path": str(prepared.probe_results_path),
                "review_summary_path": str(prepared.summary_path),
                "normalized_findings_path": str(prepared.findings_path),
                "case_summary_path": str(prepared.case_summary_path),
                "summary": summary,
            }
        )

    headers = load_headers(args.headers_file, args.cookie_file)
    base_observation = fetch_url(args.target_url, method="GET", headers=headers, timeout=args.timeout)
    links, forms = discover_surface(args.target_url, base_observation)

    findings: list[dict[str, Any]] = []
    probe_results: list[dict[str, Any]] = []

    if "TC-01" in args.cases:
        findings.extend(run_swagger_checks(args.target_url, headers, args.timeout, payload_catalog, probe_results))
    if "TC-02" in args.cases:
        findings.extend(run_actuator_checks(args.target_url, headers, args.timeout, payload_catalog, probe_results))
    if "TC-08" in args.cases:
        findings.extend(run_sensitive_query_checks(args.target_url, links, forms))
    if "TC-03" in args.cases:
        findings.extend(
            run_xss_reflection_checks(args.target_url, links, forms, headers, args.timeout, args.scan_mode, probe_results)
        )
    if "TC-05" in args.cases:
        findings.extend(run_injection_signature_checks(args.target_url, links, forms, headers, args.timeout, args.scan_mode))
    if "TC-06" in args.cases:
        findings.extend(run_ssrf_checks(args.target_url, links, forms, headers, args.timeout, args.scan_mode))
    if "TC-07" in args.cases:
        findings.extend(run_upload_checks(forms, headers, args.timeout, args.scan_mode, args.enable_upload_probes))
    if "TC-04" in args.cases:
        static_findings, static_warnings = run_static_secret_scan(args.static_target)
        findings.extend(static_findings)
        warnings.extend(static_warnings)

    case_summary = [summarize_case(case_id, findings, args) for case_id in args.cases]
    summary = summarize_findings(args, findings, warnings, case_summary)
    summary["probe_results_path"] = str(prepared.probe_results_path)
    prepared.findings_path.write_text(json.dumps(findings, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.probe_results_path.write_text(json.dumps(probe_results, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.case_summary_path.write_text(json.dumps(case_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    emit(
        {
            "status": "completed",
            "workspace_name": prepared.workspace_name,
            "run_dir": str(prepared.run_dir),
            "review_summary_path": str(prepared.summary_path),
            "normalized_findings_path": str(prepared.findings_path),
            "probe_results_path": str(prepared.probe_results_path),
            "case_summary_path": str(prepared.case_summary_path),
            "summary": summary,
            "base_request": asdict(base_observation),
        }
    )


def do_finalize_browser(args: argparse.Namespace) -> None:
    prepared = prepared_run_from_dir(args.run_dir)
    run_args = load_run_request_args(prepared)
    if run_args.execution_backend != "browser-assisted":
        emit({"error": f"run-dir is not a browser-assisted run: {prepared.run_dir}"}, 2)
    browser_results_path, browser_observations = load_browser_observations(args.browser_results_file)

    probe_results = json.loads(prepared.probe_results_path.read_text(encoding="utf-8"))
    merged_probe_results, merge_summary = merge_browser_observations(probe_results, browser_observations)

    existing_findings = json.loads(prepared.findings_path.read_text(encoding="utf-8"))
    retained_findings = [
        finding for finding in existing_findings if finding.get("tc_id") not in {"TC-01", "TC-02", "TC-03"}
    ]
    findings = retained_findings + browser_findings_from_probe_results(merged_probe_results)

    existing_summary: dict[str, Any] = {}
    if prepared.summary_path.exists():
        loaded_summary = json.loads(prepared.summary_path.read_text(encoding="utf-8"))
        if isinstance(loaded_summary, dict):
            existing_summary = loaded_summary
    warnings = list(existing_summary.get("warnings", []))
    if merge_summary["unmatched"]:
        warnings.extend(
            [
                "browser results could not be matched to pending probe records: " + "; ".join(merge_summary["unmatched"])
            ]
        )
    warnings = dedupe_preserve_order(warnings)

    case_summary = [summarize_case(case_id, findings, run_args, merged_probe_results) for case_id in run_args.cases]
    summary = summarize_findings(run_args, findings, warnings, case_summary)
    pending_browser_probes = count_pending_browser_probes(merged_probe_results, run_args.cases)
    summary["status"] = "completed" if pending_browser_probes == 0 else "awaiting_browser_execution"
    summary["browser_probe_plan_path"] = str(prepared.browser_plan_path)
    summary["browser_results_template_path"] = str(prepared.browser_results_template_path)
    summary["probe_results_path"] = str(prepared.probe_results_path)
    summary["browser_results_file"] = str(browser_results_path)
    summary["browser_results_recorded"] = merge_summary["matched"]
    summary["browser_results_unmatched"] = len(merge_summary["unmatched"])
    summary["pending_browser_probes"] = pending_browser_probes

    prepared.findings_path.write_text(json.dumps(findings, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.probe_results_path.write_text(json.dumps(merged_probe_results, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.case_summary_path.write_text(json.dumps(case_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    prepared.summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    emit(
        {
            "status": summary["status"],
            "workspace_name": prepared.workspace_name,
            "run_dir": str(prepared.run_dir),
            "browser_results_file": str(browser_results_path),
            "review_summary_path": str(prepared.summary_path),
            "normalized_findings_path": str(prepared.findings_path),
            "probe_results_path": str(prepared.probe_results_path),
            "case_summary_path": str(prepared.case_summary_path),
            "browser_results_recorded": merge_summary["matched"],
            "browser_results_unmatched": merge_summary["unmatched"],
            "pending_browser_probes": pending_browser_probes,
            "summary": summary,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare and run the security-scan phase1 scanner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command_name in ("prepare", "run"):
        command_parser = subparsers.add_parser(command_name)
        command_parser.add_argument("--target-url", required=True)
        command_parser.add_argument("--environment", required=True, choices=ENV_CHOICES)
        command_parser.add_argument("--approval-id", required=True)
        command_parser.add_argument("--scan-mode", required=True, choices=SCAN_MODE_CHOICES)
        command_parser.add_argument("--execution-backend", default="http-client", choices=EXECUTION_BACKEND_CHOICES)
        command_parser.add_argument("--profile", default=DEFAULT_PROFILE, choices=PROFILE_CHOICES)
        command_parser.add_argument("--cases", default="", help="Comma-separated phase1 case ids that override the selected profile")
        command_parser.add_argument("--workspace-name")
        command_parser.add_argument("--headers-file")
        command_parser.add_argument("--cookie-file")
        command_parser.add_argument("--static-target")
        command_parser.add_argument("--timeout", type=int, default=10)
        command_parser.add_argument("--enable-upload-probes", action="store_true")

    finalize_parser = subparsers.add_parser("finalize-browser")
    finalize_parser.add_argument("--run-dir", required=True)
    finalize_parser.add_argument("--browser-results-file", required=True)

    return parser


def normalize_args(args: argparse.Namespace) -> argparse.Namespace:
    if args.command == "finalize-browser":
        return args
    manual_cases = parse_csv_list(args.cases)
    if manual_cases:
        args.cases = manual_cases
        args.case_selection_mode = "manual"
    else:
        args.cases = cases_for_profile(args.profile)
        args.case_selection_mode = f"profile:{args.profile}"
    invalid_cases = sorted(set(args.cases) - set(CASE_CHOICES))
    if invalid_cases:
        emit({"error": f"unsupported cases: {', '.join(invalid_cases)}"}, 2)
    if args.timeout <= 0 or args.timeout > 60:
        emit({"error": "timeout must be between 1 and 60 seconds"}, 2)
    return args


def main() -> None:
    args = normalize_args(build_parser().parse_args())
    if args.command == "prepare":
        do_prepare(args)
    if args.command == "finalize-browser":
        do_finalize_browser(args)
    do_run(args)


if __name__ == "__main__":
    main()