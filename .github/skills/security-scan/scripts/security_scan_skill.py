#!/usr/bin/env python3
"""Restricted local entrypoint for the security-scan phase1 scanner."""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path


ALLOWED_CASES = {"TC-01", "TC-02", "TC-03"}
ALLOWED_PROFILES = {"quick-win", "quick-win-with-xss"}
COMMANDS = {"prepare", "run", "finalize-browser"}
SKILL_NAME = "security-scan"


def emit_error(message: str) -> None:
    print(json.dumps({"error": message}, indent=2, ensure_ascii=False))
    raise SystemExit(2)


def project_script() -> Path:
    return Path(__file__).resolve().with_name("security_scan_core.py")


def option_value(argv: list[str], option_name: str) -> str | None:
    for index, token in enumerate(argv):
        if token == option_name:
            if index + 1 >= len(argv):
                emit_error(f"{option_name} requires a value")
            return argv[index + 1]
        if token.startswith(f"{option_name}="):
            return token.split("=", 1)[1]
    return None


def has_flag(argv: list[str], flag_name: str) -> bool:
    return flag_name in argv or any(token.startswith(f"{flag_name}=") for token in argv)


def parse_cases(case_text: str) -> list[str]:
    return [item.strip() for item in case_text.split(",") if item.strip()]


def validate_prepare_or_run(argv: list[str]) -> None:
    profile = option_value(argv, "--profile") or "quick-win"
    if profile not in ALLOWED_PROFILES:
        emit_error(
            f"{SKILL_NAME} only supports profiles quick-win and quick-win-with-xss; broader scan-suite scenarios are intentionally disabled"
        )

    cases_value = option_value(argv, "--cases")
    if cases_value:
        requested_cases = parse_cases(cases_value)
        unsupported_cases = sorted(set(requested_cases) - ALLOWED_CASES)
        if unsupported_cases:
            emit_error(
                f"{SKILL_NAME} only supports TC-01, TC-02, and TC-03; unsupported cases: "
                + ", ".join(unsupported_cases)
            )

    if has_flag(argv, "--static-target"):
        emit_error(f"{SKILL_NAME} does not support --static-target because TC-04 is not part of this minimal skill")
    if has_flag(argv, "--enable-upload-probes"):
        emit_error(f"{SKILL_NAME} does not support --enable-upload-probes because TC-07 is not part of this minimal skill")


def resolve_run_dir(run_dir_text: str) -> Path:
    candidate = Path(run_dir_text).expanduser()
    if candidate.is_absolute():
        return candidate
    return (Path.cwd() / candidate).resolve()


def validate_finalize_browser(argv: list[str]) -> None:
    run_dir_text = option_value(argv, "--run-dir")
    if not run_dir_text:
        emit_error("finalize-browser requires --run-dir")

    request_path = resolve_run_dir(run_dir_text) / "request.json"
    if not request_path.exists():
        emit_error(f"request.json not found for run-dir: {request_path.parent}")

    try:
        request_payload = json.loads(request_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        emit_error(f"invalid request.json for run-dir {request_path.parent}: {error}")

    if request_payload.get("execution_backend") != "browser-assisted":
        emit_error(f"{SKILL_NAME} finalize-browser only supports browser-assisted run directories")

    run_cases = request_payload.get("cases", [])
    if not isinstance(run_cases, list):
        emit_error(f"invalid cases list in request.json for run-dir: {request_path.parent}")

    unsupported_cases = sorted(set(run_cases) - ALLOWED_CASES)
    if unsupported_cases:
        emit_error(
            f"{SKILL_NAME} finalize-browser only supports run directories containing TC-01, TC-02, and TC-03; found: "
            + ", ".join(unsupported_cases)
        )


def main() -> None:
    argv = sys.argv[1:]
    if not argv:
        emit_error("command is required: prepare, run, or finalize-browser")

    command = argv[0]
    if command not in COMMANDS:
        emit_error(f"unsupported command for {SKILL_NAME}; use prepare, run, or finalize-browser")

    if command in {"prepare", "run"}:
        validate_prepare_or_run(argv[1:])
    else:
        validate_finalize_browser(argv[1:])

    runner = project_script()
    if not runner.exists():
        emit_error(f"Bundled scanner core not found: {runner}")

    sys.argv = [str(runner), *argv]
    runpy.run_path(str(runner), run_name="__main__")


if __name__ == "__main__":
    main()