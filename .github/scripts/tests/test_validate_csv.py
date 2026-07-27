from __future__ import annotations

import csv
import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path


def _load_validate_module():
    script_path = Path(__file__).resolve().parents[1] / "testcases" / "validate.py"
    spec = importlib.util.spec_from_file_location("qa_validate", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _extract_contract_csv_columns(contract_text: str, heading: str) -> list[str]:
    pattern = rf"^## {re.escape(heading)}\n.*?```csv\n([^`]+)\n```"
    match = re.search(pattern, contract_text, re.S | re.M)
    if match is None:
        raise AssertionError(f"Missing CSV contract for {heading}")
    return [column.strip() for column in match.group(1).strip().split(",")]


def _write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)


class ValidateCsvContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validate_module = _load_validate_module()

    def test_csv_first_directory_rejects_missing_test_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "test-cases"
            feature_csv = root / "system" / "module" / "feature_cases.csv"

            _write_csv(
                root / "_index.csv",
                [
                    "TCID",
                    "Feature ID",
                    "Test Summary",
                    "Priority",
                    "Test Type",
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
                        "Yes",
                        "F-001",
                        "",
                        str(feature_csv.relative_to(root)),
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
                        "",
                        "",
                        "P0",
                        "",
                        "",
                        "",
                        "F-001",
                        "Functional",
                        "Yes",
                    ]
                ],
            )

            exit_code = self.validate_module.main([str(root), "--format", "json"])

            self.assertEqual(exit_code, 1)

    def test_csv_required_columns_match_artifact_contract(self) -> None:
        contract_path = Path(__file__).resolve().parents[2] / "contracts" / "artifact-contracts.md"
        contract_text = contract_path.read_text(encoding="utf-8")

        index_columns = _extract_contract_csv_columns(contract_text, "Testcase Index: `test-cases/_index.csv`")
        feature_columns = _extract_contract_csv_columns(contract_text, "Feature Testcase CSV")

        self.assertEqual(index_columns, self.validate_module._INDEX_REQUIRED_COLUMNS)
        self.assertEqual(feature_columns, self.validate_module._FEATURE_REQUIRED_COLUMNS)

    def test_csv_first_directory_accepts_valid_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "test-cases"
            feature_csv = root / "system" / "module" / "feature_cases.csv"

            _write_csv(
                root / "_index.csv",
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
                        "",
                        str(feature_csv.relative_to(root)),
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
                        "",
                        "",
                        "P0",
                        "",
                        "",
                        "",
                        "F-001",
                        "Functional",
                        "Yes",
                    ]
                ],
            )

            exit_code = self.validate_module.main([str(root), "--format", "json"])

            self.assertEqual(exit_code, 0)

    def test_csv_first_directory_rejects_requirement_id_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "test-cases"
            feature_csv = root / "system" / "module" / "feature_cases.csv"

            _write_csv(
                root / "_index.csv",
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
                        "",
                        str(feature_csv.relative_to(root)),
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
                        "",
                        "",
                        "P0",
                        "",
                        "",
                        "",
                        "F-999",
                        "Functional",
                        "Yes",
                    ]
                ],
            )

            exit_code = self.validate_module.main([str(root), "--format", "json"])

            self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()