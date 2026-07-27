#!/usr/bin/env python3
"""Validate testcase assets for CSV-first and optional Markdown inputs.

CSV-first validates `test-cases/` assets, including `_index.csv` schema,
feature CSV presence, and key contract fields such as `test_classification`.
Markdown input mode validates the `markdown-testcases/` structure when provided.

Exit code:
  0: OK
  1: Validation failed
"""

from __future__ import annotations

import argparse
import json
import re
import csv
from dataclasses import dataclass
from pathlib import Path


_ALLOWED_TYPES = {
    "功能",
    "兼容性",
    "易用性",
    "性能",
    "稳定性",
    "安全性",
    "可靠性",
    "效果(AI类、资源类)",
    "效果(硬件器件类)",
    "可维护性",
    "可移植性",
    "埋点",
}


_HEADER_RE = re.compile(
    r"^##\s+\[(P[1-5])\](?:\[(反向)\])?\s+(.+?)\s*$",
    re.MULTILINE,
)

_FIELD_RE = re.compile(r"^\[(测试类型|前置条件|测试步骤|预期结果)\]\s*(.*)$", re.MULTILINE)

_PLACEHOLDER_RE = re.compile(r"\{[^\n\r{}]+\}")


@dataclass(frozen=True)
class Issue:
    code: str
    file: str
    message: str
    title: str | None = None


@dataclass(frozen=True)
class Case:
    priority: str
    is_negative: bool
    title: str
    test_type: str
    preconditions: str
    steps: str
    expected: str


_INDEX_REQUIRED_COLUMNS = [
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
]

_FEATURE_REQUIRED_COLUMNS = [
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
]

_ALLOWED_TEST_CLASSIFICATIONS = {
    "Functional Suitability",
    "Performance Efficiency",
    "Security Test",
}


def _split_cases(text: str) -> list[tuple[str, str]]:
    """Return list of (header_line, body_text) for each testcase section."""

    matches = list(_HEADER_RE.finditer(text))
    if not matches:
        return []

    sections: list[tuple[str, str]] = []
    for idx, m in enumerate(matches):
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        header = m.group(0)
        body = text[m.end() : end]
        sections.append((header, body))
    return sections


def _parse_numbered_items(blob: str) -> list[tuple[int, str]]:
    """Parse '1. xxx。2. yyy' style content.

    Accepts:
      - Chinese/ASCII period after the number
      - Separators: Chinese period '。' or newline

    Returns list of (n, text).
    """

    s = (blob or "").strip()
    if not s:
        return []

    # Normalize separators
    s = s.replace("\r\n", "\n").replace("\r", "\n")

    # Capture number tokens and content up to next number token.
    token_re = re.compile(r"(?:^|(?<=[\s。；;]))(\d+)\s*[\.．]\s*")
    parts = token_re.split(s)
    # parts: [prefix, n1, rest1, n2, rest2, ...]
    if len(parts) < 3:
        return []

    items: list[tuple[int, str]] = []
    it = iter(parts[1:])
    for n_str, rest in zip(it, it, strict=False):
        try:
            n = int(n_str)
        except ValueError:
            continue
        text_part = rest.strip()
        # Trim trailing separators
        text_part = text_part.strip("。 ")
        items.append((n, text_part))

    return items


def _validate_numbering(items: list[tuple[int, str]], *, label: str, file: Path) -> list[str]:
    errors: list[str] = []
    if not items:
        errors.append(f"{file}: [{label}] 无法解析编号步骤（请使用 1. ... 2. ... 格式）")
        return errors

    nums = [n for n, _t in items]
    if nums[0] != 1:
        errors.append(f"{file}: [{label}] 编号必须从 1 开始（当前 {nums[0]}）")

    for prev, cur in zip(nums, nums[1:]):
        if cur != prev + 1:
            errors.append(f"{file}: [{label}] 编号必须连续递增（发现 {prev} -> {cur}）")
            break

    for n, t in items:
        if not t:
            errors.append(f"{file}: [{label}] 第 {n} 条内容为空")
            break

    return errors


def _parse_case(header: str, body: str, *, file: Path) -> tuple[Case | None, list[str]]:
    errors: list[str] = []

    m = _HEADER_RE.match(header.strip())
    if not m:
        return None, [f"{file}: 用例标题行格式不正确：{header.strip()}"]

    priority = m.group(1)
    is_negative = bool(m.group(2))
    title = m.group(3).strip()
    if not title.startswith("验证"):
        errors.append(f"{file}: 用例标题建议以'验证'开头（标题：{title}）")

    fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}

    missing = [k for k in ("测试类型", "前置条件", "测试步骤", "预期结果") if k not in fields]
    if missing:
        errors.append(f"{file}: 用例缺少字段：{', '.join(missing)}（标题：{title}）")
        return None, errors

    test_type = fields["测试类型"]
    if test_type not in _ALLOWED_TYPES:
        errors.append(
            f"{file}: [测试类型] 非法值：{test_type}（标题：{title}）"
        )

    # Placeholder checks (do not allow template variables)
    for field_name in ("前置条件", "测试步骤", "预期结果"):
        if _PLACEHOLDER_RE.search(fields[field_name]):
            errors.append(
                f"{file}: [{field_name}] 包含占位符（如 {{var}}），请替换为具体数据（标题：{title}）"
            )

    steps_items = _parse_numbered_items(fields["测试步骤"])
    exp_items = _parse_numbered_items(fields["预期结果"])

    errors.extend(_validate_numbering(steps_items, label="测试步骤", file=file))
    errors.extend(_validate_numbering(exp_items, label="预期结果", file=file))

    if steps_items and exp_items and len(steps_items) != len(exp_items):
        errors.append(
            f"{file}: [测试步骤]/[预期结果] 数量不一致（{len(steps_items)} vs {len(exp_items)}，标题：{title}）"
        )

    case = Case(
        priority=priority,
        is_negative=is_negative,
        title=title,
        test_type=test_type,
        preconditions=fields["前置条件"],
        steps=fields["测试步骤"],
        expected=fields["预期结果"],
    )

    return case, errors


def _string_errors_to_issues(errors: list[str], *, file: Path) -> list[Issue]:
    issues: list[Issue] = []
    for e in errors:
        # Heuristic codes based on message content. Keep simple & stable.
        code = "VALIDATION_ERROR"
        if "未发现用例标题" in e:
            code = "NO_CASES"
        elif "缺少字段" in e:
            code = "MISSING_FIELD"
        elif "测试类型" in e and "非法值" in e:
            code = "INVALID_TEST_TYPE"
        elif "占位符" in e:
            code = "PLACEHOLDER"
        elif "编号" in e:
            code = "NUMBERING"
        elif "数量不一致" in e:
            code = "COUNT_MISMATCH"
        elif "建议以'验证'开头" in e:
            code = "TITLE_CONVENTION"
        issues.append(Issue(code=code, file=str(file), message=e))
    return issues


def validate_file(path: Path) -> list[Issue]:
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []

    sections = _split_cases(text)
    if not sections:
        # Not necessarily an error for non-case files, but for testcase files it should be.
        errors.append(f"{path}: 未发现用例标题（## [P1] ...）")
        return _string_errors_to_issues(errors, file=path)

    for header, body in sections:
        _case, case_errors = _parse_case(header, body, file=path)
        errors.extend(case_errors)

    return _string_errors_to_issues(errors, file=path)


def _case_signature(case: Case) -> str:
    # Normalize whitespace and common punctuation to reduce false negatives.
    def norm(s: str) -> str:
        s = re.sub(r"\s+", " ", s.strip())
        return s.replace("，", ",").replace("。", ".")

    neg = "NEG" if case.is_negative else "POS"
    return "|".join(
        [
            case.priority,
            neg,
            norm(case.title),
            case.test_type,
            norm(case.preconditions),
            norm(case.steps),
            norm(case.expected),
        ]
    )


def find_duplicates(md_files: list[Path]) -> list[Issue]:
    errors: list[Issue] = []
    seen: dict[str, Path] = {}

    for f in md_files:
        text = f.read_text(encoding="utf-8")
        for header, body in _split_cases(text):
            case, case_errors = _parse_case(header, body, file=f)
            # Only consider well-formed cases for duplicate detection.
            if case_errors or case is None:
                continue
            sig = _case_signature(case)
            if sig in seen:
                errors.append(
                    Issue(
                        code="DUPLICATE",
                        file=str(f),
                        message=f"DUPLICATE: {f} 与 {seen[sig]} 疑似重复用例（标题：{case.title}）",
                        title=case.title,
                    )
                )
            else:
                seen[sig] = f

    return errors


def _print_text_report(issues: list[Issue], *, files_checked: int) -> None:
    by_file: dict[str, list[Issue]] = {}
    for i in issues:
        by_file.setdefault(i.file, []).append(i)

    total = len(issues)
    files_with_issues = len(by_file)
    print(f"Issues found: {total} in {files_with_issues}/{files_checked} files")

    # Print in a stable order
    for file in sorted(by_file.keys()):
        print(f"\n=== {file} ({len(by_file[file])} issues) ===")
        for issue in by_file[file]:
            # Keep original message (already includes file) but make it readable.
            msg = issue.message
            print(f"- [{issue.code}] {msg}")


def _print_json_report(issues: list[Issue], *, files_checked: int) -> None:
    payload = {
        "status": "failed",
        "filesChecked": files_checked,
        "issueCount": len(issues),
        "issues": [
            {
                "code": i.code,
                "file": i.file,
                "message": i.message,
                **({"title": i.title} if i.title else {}),
            }
            for i in issues
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


def _iter_markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for p in root.rglob("*.md"):
        if p.name == "all_cases.md":
            continue
        if p.name == "plan.md":
            continue
        files.append(p)
    return sorted(files)


def _read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    return fieldnames, rows


def _is_csv_first_directory(target: Path) -> bool:
    return target.is_dir() and (target / "_index.csv").exists()


def validate_csv_first_directory(root: Path) -> list[Issue]:
    issues: list[Issue] = []
    index_path = root / "_index.csv"
    if not index_path.exists():
        return [
            Issue(
                code="MISSING_INDEX",
                file=str(root),
                message=f"{root}: 缺少 test-cases/_index.csv",
            )
        ]

    fieldnames, rows = _read_csv_rows(index_path)
    missing_columns = [column for column in _INDEX_REQUIRED_COLUMNS if column not in fieldnames]
    if missing_columns:
        issues.append(
            Issue(
                code="MISSING_INDEX_COLUMN",
                file=str(index_path),
                message=f"{index_path}: _index.csv 缺少列：{', '.join(missing_columns)}",
            )
        )

    seen_tcids: set[str] = set()
    index_requirement_by_tcid: dict[str, str] = {}
    feature_paths_by_tcid: dict[str, Path] = {}
    for row_number, row in enumerate(rows, start=2):
        tcid = (row.get("TCID") or "").strip()
        if not tcid:
            issues.append(
                Issue(
                    code="MISSING_TCID",
                    file=str(index_path),
                    message=f"{index_path}: 第 {row_number} 行缺少 TCID",
                )
            )
            continue

        if tcid in seen_tcids:
            issues.append(
                Issue(
                    code="DUPLICATE_TCID",
                    file=str(index_path),
                    message=f"{index_path}: TCID 重复：{tcid}",
                    title=tcid,
                )
            )
        seen_tcids.add(tcid)

        test_classification = (row.get("test_classification") or "").strip()
        if not test_classification:
            issues.append(
                Issue(
                    code="MISSING_TEST_CLASSIFICATION",
                    file=str(index_path),
                    message=f"{index_path}: TCID {tcid} 缺少 test_classification",
                    title=tcid,
                )
            )
        elif test_classification not in _ALLOWED_TEST_CLASSIFICATIONS:
            issues.append(
                Issue(
                    code="INVALID_TEST_CLASSIFICATION",
                    file=str(index_path),
                    message=(
                        f"{index_path}: TCID {tcid} 的 test_classification 非法：{test_classification}"
                    ),
                    title=tcid,
                )
            )

        requirement_id = (row.get("Linked Requirement") or "").strip()
        if not requirement_id:
            issues.append(
                Issue(
                    code="MISSING_LINKED_REQUIREMENT",
                    file=str(index_path),
                    message=f"{index_path}: TCID {tcid} 缺少 Linked Requirement",
                    title=tcid,
                )
            )
        else:
            index_requirement_by_tcid[tcid] = requirement_id

        csv_file_path = (row.get("CSV File Path") or "").strip()
        if not csv_file_path:
            issues.append(
                Issue(
                    code="MISSING_CSV_FILE_PATH",
                    file=str(index_path),
                    message=f"{index_path}: TCID {tcid} 缺少 CSV File Path",
                    title=tcid,
                )
            )
            continue

        feature_path = root / csv_file_path
        if not feature_path.exists():
            issues.append(
                Issue(
                    code="MISSING_FEATURE_CSV",
                    file=str(index_path),
                    message=f"{index_path}: TCID {tcid} 引用的 CSV 不存在：{csv_file_path}",
                    title=tcid,
                )
            )
        else:
            feature_paths_by_tcid[tcid] = feature_path

    for feature_csv in sorted(root.rglob("*.csv")):
        if feature_csv.name == "_index.csv":
            continue
        feature_columns, feature_rows = _read_csv_rows(feature_csv)
        missing_feature_columns = [column for column in _FEATURE_REQUIRED_COLUMNS if column not in feature_columns]
        if missing_feature_columns:
            issues.append(
                Issue(
                    code="MISSING_FEATURE_COLUMN",
                    file=str(feature_csv),
                    message=f"{feature_csv}: 功能 CSV 缺少列：{', '.join(missing_feature_columns)}",
                )
            )

        for row_number, row in enumerate(feature_rows, start=2):
            tcid = (row.get("TCID") or "").strip()
            if not tcid:
                issues.append(
                    Issue(
                        code="MISSING_TCID",
                        file=str(feature_csv),
                        message=f"{feature_csv}: 第 {row_number} 行缺少 TCID",
                    )
                )
            requirement_id = (row.get("Requirement ID") or "").strip()
            if not requirement_id:
                issues.append(
                    Issue(
                        code="MISSING_REQUIREMENT_ID",
                        file=str(feature_csv),
                        message=f"{feature_csv}: 第 {row_number} 行缺少 Requirement ID",
                        title=tcid or None,
                    )
                )
                continue

            expected_requirement_id = index_requirement_by_tcid.get(tcid)
            if expected_requirement_id and expected_requirement_id != requirement_id:
                issues.append(
                    Issue(
                        code="REQUIREMENT_ID_MISMATCH",
                        file=str(feature_csv),
                        message=(
                            f"{feature_csv}: TCID {tcid} 的 Requirement ID ({requirement_id}) "
                            f"与 _index.csv 中的 Linked Requirement ({expected_requirement_id}) 不一致"
                        ),
                        title=tcid,
                    )
                )

    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate testcase assets")
    parser.add_argument(
        "path",
        nargs="?",
        default="test-cases",
        help="Path to test-cases/ directory, markdown-testcases/ directory, or a .md file",
    )
    parser.add_argument(
        "--single",
        dest="single",
        default=None,
        help="Validate a single md file path (overrides positional path)",
    )
    parser.add_argument(
        "--check-duplicates",
        action="store_true",
        help="Detect duplicate testcases across files (enabled by default)",
    )
    parser.add_argument(
        "--no-check-duplicates",
        action="store_true",
        help="Disable duplicate detection",
    )
    parser.add_argument(
        "--duplicates-only",
        action="store_true",
        help="Only run duplicate detection (requires --check-duplicates)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format",
    )
    args = parser.parse_args(argv)

    # Default behavior: strict mode, check duplicates.
    if not args.check_duplicates and not args.no_check_duplicates:
        args.check_duplicates = True
    if args.no_check_duplicates:
        args.check_duplicates = False
    if args.duplicates_only:
        args.check_duplicates = True

    target_path = args.single if args.single else args.path
    target = Path(target_path).expanduser().resolve()
    if not target.exists():
        print(f"Path not found: {target}")
        return 1

    if _is_csv_first_directory(target):
        issues = validate_csv_first_directory(target)
        files_checked = len([path for path in target.rglob("*.csv")])
    else:
        md_files: list[Path]
        if target.is_file():
            md_files = [target]
        else:
            md_files = _iter_markdown_files(target)

        issues = []

        if not args.duplicates_only:
            for f in md_files:
                issues.extend(validate_file(f))

        if args.check_duplicates:
            issues.extend(find_duplicates(md_files))

        files_checked = len(md_files)

    if issues:
        if args.format == "json":
            _print_json_report(issues, files_checked=files_checked)
        else:
            _print_text_report(issues, files_checked=files_checked)
        return 1

    if args.format == "json":
        payload = {"status": "ok", "filesChecked": files_checked, "issueCount": 0, "issues": []}
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    else:
        suffix = " (duplicates checked)" if args.check_duplicates else ""
        print(f"OK ({files_checked} files){suffix}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
