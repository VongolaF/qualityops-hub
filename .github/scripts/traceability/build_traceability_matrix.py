#!/usr/bin/env python3
"""Build a deterministic QA traceability matrix from one run directory."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MATRIX_COLUMNS = [
    "Source Ref",
    "Feature ID",
    "AC ID",
    "Risk ID",
    "TCID",
    "Test Type",
    "Automation Script",
    "Execution Status",
    "Evidence",
    "Defect ID",
    "Report Section",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MATRIX_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _as_list(value: Any) -> list[Any]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


def _stringify_ref(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("key", "url", "id", "pageId", "section", "field"):
            if value.get(key):
                return str(value[key])
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _join_values(values: list[Any]) -> str:
    normalized = [str(value).strip() for value in values if str(value).strip()]
    return ";".join(dict.fromkeys(normalized))


def _extract_ac_ids(feature: dict[str, Any], case_row: dict[str, str] | None = None) -> str:
    case_row = case_row or {}
    for key in ("AC ID", "Acceptance Criteria ID", "Acceptance Criteria"):
        if case_row.get(key):
            return case_row[key].strip()

    ids: list[Any] = []
    for item in _as_list(feature.get("acceptanceCriteria")):
        if isinstance(item, dict):
            ids.append(item.get("id") or item.get("acId") or item.get("statement") or "")
        else:
            ids.append(item)
    return _join_values(ids)


def _extract_risk_ids(feature: dict[str, Any], case_row: dict[str, str] | None = None) -> str:
    case_row = case_row or {}
    for key in ("Risk ID", "Gap ID"):
        if case_row.get(key):
            return case_row[key].strip()
    values: list[Any] = []
    for key in ("riskId", "riskIds", "risks", "gapId", "gapIds"):
        values.extend(_as_list(feature.get(key)))
    return _join_values(values)


def _source_refs(feature: dict[str, Any]) -> str:
    return _join_values([_stringify_ref(ref) for ref in _as_list(feature.get("sourceRefs"))])


def _load_features(run_root: Path) -> dict[str, dict[str, Any]]:
    payload = _read_json(run_root / "requirements" / "_feature_list.json", {})
    features = payload.get("features") if isinstance(payload, dict) else []
    return {
        str(feature.get("id", "")).strip(): feature
        for feature in features
        if isinstance(feature, dict) and str(feature.get("id", "")).strip()
    }


def _load_test_cases(run_root: Path) -> list[dict[str, str]]:
    return _read_csv_rows(run_root / "test-cases" / "_index.csv")


def _load_automation_by_tcid(run_root: Path) -> dict[str, str]:
    payload = _read_json(run_root / "automation" / "_index.json", {})
    entries: list[Any]
    if isinstance(payload, dict):
        entries = _as_list(payload.get("scripts") or payload.get("items") or payload.get("tests"))
    else:
        entries = _as_list(payload)

    mapping: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        path = str(entry.get("scriptPath") or entry.get("path") or entry.get("file") or "").strip()
        tcids = _as_list(entry.get("tcid") or entry.get("TCID") or entry.get("tcids") or entry.get("testCases"))
        for tcid in tcids:
            tcid_text = str(tcid).strip()
            if tcid_text and path:
                mapping[tcid_text] = path
    return mapping


def _load_execution_by_tcid(run_root: Path) -> dict[str, dict[str, str]]:
    execution_root = run_root / "execution"
    mapping: dict[str, dict[str, str]] = {}
    if not execution_root.exists():
        return mapping
    for csv_path in sorted(execution_root.rglob("*.csv")):
        for row in _read_csv_rows(csv_path):
            tcid = (row.get("TCID") or "").strip()
            if tcid:
                mapping[tcid] = row
    return mapping


def _load_defects_by_tcid(run_root: Path) -> dict[str, str]:
    payload = _read_json(run_root / "defects" / "_index.json", {})
    defects = payload.get("defects") if isinstance(payload, dict) else []
    mapping: dict[str, str] = {}
    for defect in defects or []:
        if not isinstance(defect, dict):
            continue
        defect_id = str(defect.get("jiraKey") or defect.get("id") or "").strip()
        for tcid in _as_list(defect.get("affectedTCIDs") or defect.get("relatedTCIDs")):
            tcid_text = str(tcid).strip()
            if tcid_text and defect_id:
                mapping[tcid_text] = defect_id
    return mapping


def _load_report_section(run_root: Path) -> str:
    payload = _read_json(run_root / "reports" / "_manifest.json", {})
    traceability = payload.get("traceability") if isinstance(payload, dict) else None
    if isinstance(traceability, dict) and traceability.get("reportSection"):
        return str(traceability["reportSection"])
    return "Traceability Coverage"


def build_traceability(run_root: Path) -> tuple[list[dict[str, str]], dict[str, Any], dict[str, Any]]:
    features = _load_features(run_root)
    cases = _load_test_cases(run_root)
    automation_by_tcid = _load_automation_by_tcid(run_root)
    execution_by_tcid = _load_execution_by_tcid(run_root)
    defects_by_tcid = _load_defects_by_tcid(run_root)
    report_section = _load_report_section(run_root)

    cases_by_feature: dict[str, list[dict[str, str]]] = {}
    orphan_test_cases: list[str] = []
    for case in cases:
        tcid = (case.get("TCID") or "").strip()
        feature_id = (case.get("Feature ID") or case.get("Linked Requirement") or "").strip()
        if feature_id in features:
            cases_by_feature.setdefault(feature_id, []).append(case)
        elif tcid:
            orphan_test_cases.append(tcid)

    rows: list[dict[str, str]] = []
    uncovered_features: list[str] = []
    passed_without_evidence: list[str] = []
    failed_without_defect: list[str] = []
    test_cases_with_execution = 0
    passed = 0
    failed = 0
    blocked = 0
    not_run = 0
    evidence_required = 0
    evidence_present = 0

    for feature_id, feature in features.items():
        feature_cases = cases_by_feature.get(feature_id, [])
        if not feature_cases:
            uncovered_features.append(feature_id)
            rows.append(
                {
                    "Source Ref": _source_refs(feature),
                    "Feature ID": feature_id,
                    "AC ID": _extract_ac_ids(feature),
                    "Risk ID": _extract_risk_ids(feature),
                    "TCID": "",
                    "Test Type": "",
                    "Automation Script": "",
                    "Execution Status": "Not Covered",
                    "Evidence": "",
                    "Defect ID": "",
                    "Report Section": report_section,
                }
            )
            continue

        for case in feature_cases:
            tcid = (case.get("TCID") or "").strip()
            execution = execution_by_tcid.get(tcid, {})
            status = (execution.get("Status") or "Not Run").strip() or "Not Run"
            evidence = (execution.get("Evidence") or "").strip()
            defect_id = (execution.get("Defect ID") or defects_by_tcid.get(tcid) or "").strip()

            if status != "Not Run":
                test_cases_with_execution += 1
            if status == "Passed":
                passed += 1
                evidence_required += 1
                if evidence:
                    evidence_present += 1
                else:
                    passed_without_evidence.append(tcid)
            elif status == "Failed":
                failed += 1
                if not defect_id:
                    failed_without_defect.append(tcid)
            elif status == "Blocked":
                blocked += 1
            else:
                not_run += 1

            rows.append(
                {
                    "Source Ref": _source_refs(feature),
                    "Feature ID": feature_id,
                    "AC ID": _extract_ac_ids(feature, case),
                    "Risk ID": _extract_risk_ids(feature, case),
                    "TCID": tcid,
                    "Test Type": (case.get("Test Type") or "").strip(),
                    "Automation Script": automation_by_tcid.get(tcid, ""),
                    "Execution Status": status,
                    "Evidence": evidence,
                    "Defect ID": defect_id,
                    "Report Section": report_section,
                }
            )

    for tcid in orphan_test_cases:
        case = next((item for item in cases if (item.get("TCID") or "").strip() == tcid), {})
        rows.append(
            {
                "Source Ref": "",
                "Feature ID": (case.get("Feature ID") or case.get("Linked Requirement") or "").strip(),
                "AC ID": (case.get("AC ID") or "").strip(),
                "Risk ID": (case.get("Risk ID") or "").strip(),
                "TCID": tcid,
                "Test Type": (case.get("Test Type") or "").strip(),
                "Automation Script": automation_by_tcid.get(tcid, ""),
                "Execution Status": "Orphan Test Case",
                "Evidence": "",
                "Defect ID": "",
                "Report Section": report_section,
            }
        )

    feature_total = len(features)
    feature_covered = feature_total - len(uncovered_features)
    test_case_total = len(cases)

    def pct(numerator: int, denominator: int) -> float:
        if denominator == 0:
            return 100.0
        return round((numerator / denominator) * 100, 2)

    coverage = {
        "generatedAt": _utc_now(),
        "totals": {
            "featuresTotal": feature_total,
            "featuresCovered": feature_covered,
            "testCasesTotal": test_case_total,
            "testCasesWithExecution": test_cases_with_execution,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "notRun": not_run,
            "evidenceRequired": evidence_required,
            "evidencePresent": evidence_present,
        },
        "coverage": {
            "featureCoveragePercent": pct(feature_covered, feature_total),
            "testExecutionCoveragePercent": pct(test_cases_with_execution, test_case_total),
            "evidenceCoveragePercent": pct(evidence_present, evidence_required),
        },
        "gaps": {
            "uncoveredFeatures": uncovered_features,
            "orphanTestCases": sorted(orphan_test_cases),
            "passedWithoutEvidence": sorted(passed_without_evidence),
            "failedWithoutDefect": sorted(failed_without_defect),
        },
    }

    blocking_issue_count = sum(
        len(coverage["gaps"][key])
        for key in ("uncoveredFeatures", "orphanTestCases", "passedWithoutEvidence")
    )
    audit = {
        "generatedAt": coverage["generatedAt"],
        "status": "ready" if blocking_issue_count == 0 else "partial",
        "matrixPath": "traceability/_matrix.csv",
        "coveragePath": "traceability/_coverage.json",
        "blockingIssueCount": blocking_issue_count,
        "warnings": [
            f"Failed TCID without linked defect: {tcid}"
            for tcid in coverage["gaps"]["failedWithoutDefect"]
        ],
    }
    return rows, coverage, audit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build QA traceability artifacts for one run directory")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/ or an equivalent run directory")
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(f"Run directory not found: {run_root}")
        return 1

    rows, coverage, audit = build_traceability(run_root)
    trace_root = run_root / "traceability"
    _write_csv(trace_root / "_matrix.csv", rows)
    _write_json(trace_root / "_coverage.json", coverage)
    _write_json(trace_root / "_audit_manifest.json", audit)
    print(f"Traceability matrix built: {trace_root / '_matrix.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())