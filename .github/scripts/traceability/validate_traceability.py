#!/usr/bin/env python3
"""Validate QA traceability artifacts for one run directory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _load_builder():
    scripts_dir = Path(__file__).resolve().parent
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import build_traceability_matrix

    return build_traceability_matrix


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(run_root: Path, *, rebuild: bool) -> list[dict[str, str]]:
    builder = _load_builder()
    trace_root = run_root / "traceability"
    matrix_path = trace_root / "_matrix.csv"
    coverage_path = trace_root / "_coverage.json"
    audit_path = trace_root / "_audit_manifest.json"

    if rebuild or not (matrix_path.exists() and coverage_path.exists() and audit_path.exists()):
        builder.main([str(run_root)])

    issues: list[dict[str, str]] = []
    if not matrix_path.exists():
        issues.append({"code": "MISSING_MATRIX", "message": f"Missing {matrix_path}"})
    if not coverage_path.exists():
        issues.append({"code": "MISSING_COVERAGE", "message": f"Missing {coverage_path}"})
    if not audit_path.exists():
        issues.append({"code": "MISSING_AUDIT", "message": f"Missing {audit_path}"})
    if issues:
        return issues

    coverage = _read_json(coverage_path, {})
    gaps = coverage.get("gaps", {}) if isinstance(coverage, dict) else {}
    for feature_id in gaps.get("uncoveredFeatures", []) or []:
        issues.append(
            {
                "code": "UNCOVERED_FEATURE",
                "message": f"Feature has no linked testcase: {feature_id}",
            }
        )
    for tcid in gaps.get("orphanTestCases", []) or []:
        issues.append(
            {
                "code": "ORPHAN_TESTCASE",
                "message": f"TCID links to an unknown feature: {tcid}",
            }
        )
    for tcid in gaps.get("passedWithoutEvidence", []) or []:
        issues.append(
            {
                "code": "PASSED_WITHOUT_EVIDENCE",
                "message": f"Passed TCID is missing evidence: {tcid}",
            }
        )
    return issues


def _print_text(issues: list[dict[str, str]]) -> None:
    if not issues:
        print("OK: traceability validation passed")
        return
    print(f"Issues found: {len(issues)} traceability issue(s)")
    for issue in issues:
        print(f"- [{issue['code']}] {issue['message']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate QA traceability artifacts")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/ or an equivalent run directory")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild traceability artifacts before validation")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(f"Run directory not found: {run_root}")
        return 1

    issues = _validate(run_root, rebuild=args.rebuild)
    if args.format == "json":
        print(json.dumps({"status": "failed" if issues else "ok", "issues": issues}, ensure_ascii=False, sort_keys=True))
    else:
        _print_text(issues)
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())