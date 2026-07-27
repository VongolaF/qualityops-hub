from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
import zipfile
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


def _build_csv_first_fixture(root: Path) -> Path:
    test_cases_root = root / "test-cases"
    feature_csv = test_cases_root / "system" / "module" / "feature_cases.csv"

    _write_csv(
        test_cases_root / "_index.csv",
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
                str(feature_csv.relative_to(test_cases_root)),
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

    return test_cases_root


class ExportCsvFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.to_excel = _load_module("testcases/to_excel.py", "qa_to_excel")
        cls.xmind_generator = _load_module("testcases/xmind_generator.py", "qa_xmind_generator")

    def test_to_excel_exports_csv_first_case_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = _build_csv_first_fixture(Path(tmp_dir))
            output = Path(tmp_dir) / "export.xlsx"

            exit_code = self.to_excel.main([str(root), "-o", str(output)])

            self.assertEqual(exit_code, 0)
            self.assertTrue(output.exists())
            with zipfile.ZipFile(output) as archive:
                sheet_xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
            self.assertIn("创建成功", sheet_xml)
            self.assertIn("输入有效值并提交", sheet_xml)
            self.assertIn("Functional Suitability", sheet_xml)
            self.assertIn("F-001", sheet_xml)

    def test_xmind_exports_csv_first_case_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = _build_csv_first_fixture(Path(tmp_dir))
            output = Path(tmp_dir) / "export.xmind"

            exit_code = self.xmind_generator.main([str(root), "-o", str(output), "--title", "测试用例"])

            self.assertEqual(exit_code, 0)
            self.assertTrue(output.exists())
            with zipfile.ZipFile(output) as archive:
                content = json.loads(archive.read("content.json").decode("utf-8"))
            dumped = json.dumps(content, ensure_ascii=False)
            self.assertIn("创建成功", dumped)
            self.assertIn("测试用例", dumped)
            self.assertIn("Functional Suitability", dumped)
            self.assertIn("F-001", dumped)


if __name__ == "__main__":
    unittest.main()