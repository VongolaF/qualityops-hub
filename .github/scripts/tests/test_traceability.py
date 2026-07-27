from __future__ import annotations

import csv
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path


def _load_module(script_name: str, module_name: str):
    script_path = Path(__file__).resolve().parents[1] / script_name
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _extract_contract_csv_columns(contract_text: str, heading: str) -> list[str]:
    pattern = rf"^## {re.escape(heading)}\n.*?```csv\n([^`]+)\n```"
    match = re.search(pattern, contract_text, re.S | re.M)
    if match is None:
        raise AssertionError(f"Missing CSV contract for {heading}")
    return [column.strip() for column in match.group(1).strip().split(",")]


def _build_run_fixture(root: Path, *, include_uncovered_feature: bool = False) -> Path:
    run_root = root / "artifacts" / "20260702-120000"
    features = [
        {
            "id": "F-001",
            "name": "条目创建",
            "priority": "P0",
            "acceptanceCriteria": ["AC-001"],
            "businessRules": ["BR-001"],
            "sourceRefs": [{"type": "jira", "key": "PROJ-123"}],
        }
    ]
    if include_uncovered_feature:
        features.append(
            {
                "id": "F-002",
                "name": "条目审批",
                "priority": "P1",
                "acceptanceCriteria": ["AC-002"],
                "businessRules": [],
                "sourceRefs": [{"type": "jira", "key": "PROJ-124"}],
            }
        )

    _write_json(
        run_root / "requirements" / "_feature_list.json",
        {
            "meta": {
                "analyzedAt": "2026-07-02T12:00:00Z",
                "sources": ["PROJ-123"],
                "featureCount": len(features),
            },
            "features": features,
        },
    )

    feature_csv = run_root / "test-cases" / "system" / "module" / "feature_cases.csv"
    _write_csv(
        run_root / "test-cases" / "_index.csv",
        [
            "TCID",
            "Feature ID",
            "Test Summary",
            "Priority",
            "Test Type",
            "test_classification",
            "Automation Candidate",
            "Linked Requirement",
            "Linked Jira Issue",
            "CSV File Path",
        ],
        [
            [
                "ENTRY-CREATE-0001",
                "F-001",
                "创建成功",
                "P0",
                "Functional",
                "Functional Suitability",
                "Yes",
                "F-001",
                "PROJ-T-1",
                str(feature_csv.relative_to(run_root / "test-cases")),
            ]
        ],
    )
    _write_csv(
        feature_csv,
        [
            "TCID",
            "Test Summary",
            "Action",
            "Result",
            "Linked Issues",
            "Assignee",
            "Priority",
            "Test Repository Path",
            "Test Plan Linked",
            "DevOps Team",
            "Requirement ID",
            "Test Type",
            "Automation Candidate",
        ],
        [
            [
                "ENTRY-CREATE-0001",
                "创建成功",
                "输入有效值并提交",
                "保存成功",
                "PROJ-123",
                "",
                "P0",
                "tests/e2e/entry-create.spec.ts",
                "",
                "",
                "F-001",
                "Functional",
                "Yes",
            ]
        ],
    )

    _write_json(
        run_root / "automation" / "_index.json",
        {
            "scripts": [
                {
                    "tcid": "ENTRY-CREATE-0001",
                    "scriptPath": "automation/playwright/entry-create.spec.ts",
                    "framework": "Playwright",
                }
            ]
        },
    )
    _write_csv(
        run_root / "execution" / "feature_execution_result.csv",
        [
            "TCID",
            "Test Summary",
            "Status",
            "Priority",
            "Actual Result",
            "Evidence",
            "Defect ID",
            "Executed At",
            "Notes",
        ],
        [
            [
                "ENTRY-CREATE-0001",
                "创建成功",
                "Passed",
                "P0",
                "保存成功",
                "execution/screenshots/ENTRY-CREATE-0001/step-1_passed.png",
                "",
                "2026-07-02T12:30:00Z",
                "",
            ]
        ],
    )
    _write_json(
        run_root / "defects" / "_index.json",
        {"meta": {"totalDefectsFound": 0}, "defects": []},
    )
    _write_json(
        run_root / "reports" / "_manifest.json",
        {
            "status": "success",
            "artifacts": {"markdown": "reports/_final_report.md"},
            "traceability": {"reportSection": "Traceability Coverage"},
        },
    )
    return run_root


class TraceabilityScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builder = _load_module("traceability/build_traceability_matrix.py", "qa_trace_builder")
        cls.validator = _load_module("traceability/validate_traceability.py", "qa_trace_validator")

    def test_builder_generates_matrix_coverage_and_audit_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = _build_run_fixture(Path(tmp_dir))

            exit_code = self.builder.main([str(run_root)])

            self.assertEqual(exit_code, 0)
            matrix_path = run_root / "traceability" / "_matrix.csv"
            coverage_path = run_root / "traceability" / "_coverage.json"
            audit_path = run_root / "traceability" / "_audit_manifest.json"
            self.assertTrue(matrix_path.exists())
            self.assertTrue(coverage_path.exists())
            self.assertTrue(audit_path.exists())

            with matrix_path.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["Feature ID"], "F-001")
            self.assertEqual(rows[0]["TCID"], "ENTRY-CREATE-0001")
            self.assertEqual(rows[0]["Execution Status"], "Passed")
            self.assertEqual(rows[0]["Automation Script"], "automation/playwright/entry-create.spec.ts")

            coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
            self.assertEqual(coverage["coverage"]["featureCoveragePercent"], 100.0)
            self.assertEqual(coverage["coverage"]["evidenceCoveragePercent"], 100.0)
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            self.assertEqual(audit["status"], "ready")

    def test_traceability_matrix_columns_match_artifact_contract(self) -> None:
        contract_path = Path(__file__).resolve().parents[2] / "contracts" / "artifact-contracts.md"
        contract_text = contract_path.read_text(encoding="utf-8")

        matrix_columns = _extract_contract_csv_columns(contract_text, "Traceability Matrix: `traceability/_matrix.csv`")

        self.assertEqual(matrix_columns, self.builder.MATRIX_COLUMNS)

    def test_validator_rejects_uncovered_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = _build_run_fixture(Path(tmp_dir), include_uncovered_feature=True)
            self.builder.main([str(run_root)])

            exit_code = self.validator.main([str(run_root)])

            self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()