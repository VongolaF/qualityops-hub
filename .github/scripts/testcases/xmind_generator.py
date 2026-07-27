#!/usr/bin/env python3
"""Generate XMind files from testcase assets or requirement text."""

from __future__ import annotations

import argparse
import csv
import json
import re
import uuid
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


_HEADER_RE = re.compile(
    r"^##\s+\[(P[1-5])\](?:\[(反向)\])?\s+(.+?)\s*$",
    re.MULTILINE,
)
_FIELD_RE = re.compile(r"^\[(测试类型|前置条件|测试步骤|预期结果)\]\s*(.*)$", re.MULTILINE)
_REQ_HEADING_RE = re.compile(r"^(\d+(?:\.\d+)*)[\.\s]+(.+)$")
_BULLET_RE = re.compile(r"^[\-\*\u2022]\s+")

_FEATURE_KEYWORDS = (
    "设置",
    "上传",
    "输入",
    "显示",
    "校验",
    "功能",
    "列表",
    "详情",
    "查询",
    "保存",
    "编辑",
    "删除",
    "导出",
    "切换",
)
_RULE_KEYWORDS = ("规则", "限制", "支持", "默认", "最多", "最少", "必须", "不可", "允许")
_EXCEPTION_KEYWORDS = ("异常", "超时", "中断", "网络", "失败重试", "服务错误", "接口错误")
_PRIORITY_MARKERS = {
    "P1": ["priority-1"],
    "P2": ["priority-2"],
    "P3": ["priority-3"],
    "P4": ["priority-4"],
    "P5": ["priority-5"],
}

MARKDOWN_CASES_DIRNAME = "markdown-testcases"


@dataclass(frozen=True)
class MarkdownCase:
    item: str
    point: str
    priority: str
    is_negative: bool
    title: str
    test_type: str
    preconditions: str
    steps: str
    expected: str


@dataclass(frozen=True)
class CsvCase:
    item: str
    point: str
    priority: str
    title: str
    test_type: str
    test_classification: str
    requirement_id: str
    action: str
    result: str


class XMindGenerator:
    def create_topic(
        self,
        title: str,
        *,
        note: str | None = None,
        markers: list[str] | None = None,
        children: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        topic: dict[str, Any] = {
            "id": self._new_id(),
            "class": "topic",
            "title": title,
        }
        filtered_children = [child for child in (children or []) if child]
        if filtered_children:
            topic["children"] = {"attached": filtered_children}
        if note:
            topic["notes"] = {"plain": {"content": note}}
        if markers:
            topic["markers"] = [{"markerId": marker} for marker in markers]
        return topic

    def parse_requirements_to_structure(self, requirements_text: str) -> list[dict[str, Any]]:
        roots: list[dict[str, Any]] = []
        stack: list[tuple[int, dict[str, Any]]] = []

        for raw_line in requirements_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            heading_match = _REQ_HEADING_RE.match(line)
            if heading_match:
                level = len(heading_match.group(1).split("."))
                node = {"title": heading_match.group(2).strip(), "children": []}
                while stack and stack[-1][0] >= level:
                    stack.pop()
                if stack:
                    stack[-1][1]["children"].append(node)
                else:
                    roots.append(node)
                stack.append((level, node))
                continue

            line = _BULLET_RE.sub("", line)
            if not stack:
                roots.append({"title": line, "children": []})
                continue

            if self._looks_like_feature(line) or self._looks_like_rule(line) or stack:
                stack[-1][1]["children"].append({"title": line, "children": []})

        return roots

    def create_test_cases_structure(self, structure: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [self._requirement_node_to_topic(node) for node in structure]

    def generate_xmind(
        self,
        output_path: str | Path,
        root_title: str,
        structure: list[dict[str, Any]],
    ) -> Path:
        output = Path(output_path).expanduser().resolve()
        if output.suffix.lower() != ".xmind":
            output = output.with_suffix(".xmind")
        output.parent.mkdir(parents=True, exist_ok=True)

        root_topic = self.create_topic(root_title, children=structure)
        sheet_id = self._new_id()
        content = [
            {
                "id": sheet_id,
                "class": "sheet",
                "title": root_title,
                "rootTopic": root_topic,
            }
        ]
        metadata = {
            "creator": {"name": "GitHub Copilot CLI"},
            "activeSheetId": sheet_id,
        }
        manifest = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<manifest xmlns="urn:xmind:xmap:xmlns:manifest:1.0">
  <file-entry full-path="content.json" media-type="text/json"/>
  <file-entry full-path="metadata.json" media-type="text/json"/>
</manifest>
"""

        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("content.json", json.dumps(content, ensure_ascii=False, indent=2))
            archive.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
            archive.writestr("META-INF/manifest.xml", manifest)

        return output

    def load_markdown_cases(self, target: str | Path) -> list[MarkdownCase]:
        source = Path(target).expanduser().resolve()
        cases: list[MarkdownCase] = []
        for md_path in self._discover_md_files(source):
            item, point = self._infer_item_point(md_path)
            text = md_path.read_text(encoding="utf-8")
            for header, body in self._split_cases(text):
                header_match = _HEADER_RE.match(header.strip())
                if not header_match:
                    continue
                fields = {key: value.strip() for key, value in _FIELD_RE.findall(body)}
                missing = {"测试类型", "前置条件", "测试步骤", "预期结果"} - fields.keys()
                if missing:
                    continue
                cases.append(
                    MarkdownCase(
                        item=item,
                        point=point,
                        priority=header_match.group(1),
                        is_negative=bool(header_match.group(2)),
                        title=header_match.group(3).strip(),
                        test_type=fields["测试类型"],
                        preconditions=fields["前置条件"],
                        steps=fields["测试步骤"],
                        expected=fields["预期结果"],
                    )
                )
        return cases

    def create_markdown_test_cases_structure(
        self, cases: list[MarkdownCase]
    ) -> list[dict[str, Any]]:
        grouped: dict[str, dict[str, dict[str, list[MarkdownCase]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        for case in cases:
            grouped[case.item or "未分组"][case.point or "未命名测试点"][self._classify_case(case)].append(case)

        item_topics: list[dict[str, Any]] = []
        category_order = ("正向用例", "负向用例", "边界值用例", "异常用例")

        for item, points in grouped.items():
            point_topics: list[dict[str, Any]] = []
            for point, categories in points.items():
                category_topics: list[dict[str, Any]] = []
                for category in category_order:
                    case_list = categories.get(category, [])
                    if not case_list:
                        continue
                    case_topics = [
                        self.create_topic(
                            case.title,
                            note=self._build_case_note(case),
                            markers=_PRIORITY_MARKERS.get(case.priority),
                        )
                        for case in case_list
                    ]
                    category_topics.append(self.create_topic(category, children=case_topics))
                point_topics.append(self.create_topic(point, children=category_topics))
            item_topics.append(self.create_topic(item, children=point_topics))
        return item_topics

    def create_xmind_from_markdown(
        self, target: str | Path, output_path: str | Path, *, root_title: str = "测试用例"
    ) -> Path:
        cases = self.load_markdown_cases(target)
        structure = self.create_markdown_test_cases_structure(cases)
        return self.generate_xmind(output_path, root_title, structure)

    def create_xmind_from_csv_first(
        self, target: str | Path, output_path: str | Path, *, root_title: str = "测试用例"
    ) -> Path:
        cases = self.load_csv_cases(target)
        structure = self.create_csv_test_cases_structure(cases)
        return self.generate_xmind(output_path, root_title, structure)

    def _requirement_node_to_topic(self, node: dict[str, Any]) -> dict[str, Any]:
        title = str(node.get("title", "")).strip() or "未命名功能点"
        children = node.get("children") or []
        if not children:
            categories = [
                self.create_topic("正向用例", children=[self.create_topic(f"验证{title}正常流程")]),
                self.create_topic("负向用例", children=[self.create_topic(f"验证{title}非法输入或错误操作被拦截")]),
                self.create_topic("边界值用例", children=[self.create_topic(f"验证{title}边界条件处理正确")]),
                self.create_topic("异常用例", children=[self.create_topic(f"验证{title}异常场景处理正确")]),
            ]
            return self.create_topic(f"{title} - 测试用例", children=categories)

        return self.create_topic(
            title,
            children=[self._requirement_node_to_topic(child) for child in children],
        )

    def _build_case_note(self, case: MarkdownCase) -> str:
        return "\n".join(
            [
                f"优先级: {case.priority}",
                f"测试类型: {case.test_type}",
                f"前置条件: {case.preconditions}",
                f"测试步骤: {case.steps}",
                f"预期结果: {case.expected}",
            ]
        )

    def _build_csv_case_note(self, case: CsvCase) -> str:
        return "\n".join(
            [
                f"优先级: {case.priority}",
                f"测试类型: {case.test_type}",
                f"执行分类: {case.test_classification}",
                f"需求ID: {case.requirement_id}",
                f"测试步骤: {case.action}",
                f"预期结果: {case.result}",
            ]
        )

    def _classify_case(self, case: MarkdownCase) -> str:
        text = " ".join([case.title, case.steps, case.expected])
        if case.priority == "P4":
            return "边界值用例"
        if any(keyword in text for keyword in _EXCEPTION_KEYWORDS):
            return "异常用例"
        if case.is_negative or case.priority == "P3":
            return "负向用例"
        return "正向用例"

    def _looks_like_feature(self, line: str) -> bool:
        return any(keyword in line for keyword in _FEATURE_KEYWORDS)

    def _looks_like_rule(self, line: str) -> bool:
        return any(keyword in line for keyword in _RULE_KEYWORDS)

    def _discover_md_files(self, root: Path) -> list[Path]:
        if root.is_file() and root.suffix.lower() == ".md":
            return [root]

        test_case_dir = root
        # Optional Markdown input: accept markdown-testcases when present.
        if root.is_dir() and root.name != MARKDOWN_CASES_DIRNAME:
            candidate = root / MARKDOWN_CASES_DIRNAME
            if candidate.exists() and candidate.is_dir():
                test_case_dir = candidate

        files: list[Path] = []
        if test_case_dir.is_dir():
            for path in test_case_dir.rglob("*.md"):
                if path.name in {"all_cases.md", "plan.md"}:
                    continue
                files.append(path)
        return sorted(files)

    def _is_csv_first_directory(self, root: Path) -> bool:
        return root.is_dir() and (root / "_index.csv").exists()

    def _read_csv_rows(self, path: Path) -> list[dict[str, str]]:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def load_csv_cases(self, target: str | Path) -> list[CsvCase]:
        source = Path(target).expanduser().resolve()
        index_path = source / "_index.csv"
        index_rows = self._read_csv_rows(index_path)
        cases: list[CsvCase] = []

        for index_row in index_rows:
            csv_file_path = (index_row.get("CSV File Path") or "").strip()
            if not csv_file_path:
                continue
            feature_csv = source / csv_file_path
            if not feature_csv.exists():
                continue

            item, point = self._infer_csv_item_point(source, feature_csv)
            for row in self._read_csv_rows(feature_csv):
                cases.append(
                    CsvCase(
                        item=item,
                        point=point,
                        priority=(row.get("Priority") or index_row.get("Priority") or "").strip(),
                        title=(row.get("Test Summary") or index_row.get("Test Summary") or "").strip(),
                        test_type=(row.get("Test Type") or index_row.get("Test Type") or "").strip(),
                        test_classification=(index_row.get("test_classification") or "").strip(),
                        requirement_id=(row.get("Requirement ID") or index_row.get("Linked Requirement") or "").strip(),
                        action=(row.get("Action") or "").strip(),
                        result=(row.get("Result") or "").strip(),
                    )
                )
        return cases

    def create_csv_test_cases_structure(self, cases: list[CsvCase]) -> list[dict[str, Any]]:
        grouped: dict[str, dict[str, list[CsvCase]]] = defaultdict(lambda: defaultdict(list))
        for case in cases:
            grouped[case.item or "未分组"][case.point or "未命名测试点"].append(case)

        item_topics: list[dict[str, Any]] = []
        for item, points in grouped.items():
            point_topics: list[dict[str, Any]] = []
            for point, point_cases in points.items():
                case_topics = [
                    self.create_topic(
                        case.title,
                        note=self._build_csv_case_note(case),
                        markers=_PRIORITY_MARKERS.get(case.priority),
                    )
                    for case in point_cases
                ]
                point_topics.append(self.create_topic(point, children=case_topics))
            item_topics.append(self.create_topic(item, children=point_topics))
        return item_topics

    def _infer_item_point(self, path: Path) -> tuple[str, str]:
        parts = path.parts
        # Markdown directory path inference.
        if MARKDOWN_CASES_DIRNAME in parts:
            idx = parts.index(MARKDOWN_CASES_DIRNAME)
            if len(parts) >= idx + 3:
                return parts[idx + 1], Path(parts[idx + 2]).stem
        if path.parent != path.anchor and path.parent.name:
            return path.parent.name, path.stem
        return "", path.stem

    def _infer_csv_item_point(self, root: Path, path: Path) -> tuple[str, str]:
        relative = path.relative_to(root)
        parts = relative.parts
        if len(parts) >= 3:
            item = parts[0]
            point = "/".join(parts[1:-1]) or Path(parts[-1]).stem
            return item, point
        return "", path.stem

    def _split_cases(self, text: str) -> list[tuple[str, str]]:
        matches = list(_HEADER_RE.finditer(text))
        sections: list[tuple[str, str]] = []
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            sections.append((match.group(0), text[match.end() : end]))
        return sections

    def _new_id(self) -> str:
        return uuid.uuid4().hex


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate XMind files from testcase assets or requirements")
    parser.add_argument(
        "path",
        nargs="?",
        default="test-cases",
        help="Path to test-cases/ directory, markdown-testcases/ directory, or a single .md file",
    )
    parser.add_argument("-o", "--output", default="test-cases/export.xmind", help="Output .xmind path")
    parser.add_argument("--title", default="测试用例", help="Root topic title")
    parser.add_argument("--requirements-file", help="Source requirement text file")
    parser.add_argument("--requirements-text", help="Inline requirement text")
    args = parser.parse_args(argv)

    generator = XMindGenerator()
    output_path = Path(args.output).expanduser().resolve()

    if args.requirements_file or args.requirements_text:
        requirements_text = args.requirements_text or Path(args.requirements_file).expanduser().read_text(
            encoding="utf-8"
        )
        structure = generator.parse_requirements_to_structure(requirements_text)
        test_cases = generator.create_test_cases_structure(structure)
        result = generator.generate_xmind(output_path, args.title, test_cases)
        print(str(result))
        return 0

    input_path = Path(args.path).expanduser().resolve()
    if not input_path.exists():
        print(f"Input not found: {input_path}")
        return 1

    if generator._is_csv_first_directory(input_path):
        result = generator.create_xmind_from_csv_first(input_path, output_path, root_title=args.title)
    else:
        result = generator.create_xmind_from_markdown(input_path, output_path, root_title=args.title)
    print(str(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
