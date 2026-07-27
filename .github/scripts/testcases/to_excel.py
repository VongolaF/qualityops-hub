#!/usr/bin/env python3
"""Export testcase assets to an .xlsx without third-party deps.

Input:
    - A test-cases/ directory
    - A markdown-testcases/ directory (optional Markdown input)
    - Or a single .md file

Output:
  - An .xlsx file that Excel can open directly

This is intentionally minimal and uses a small OOXML writer (zip of XML parts).
"""

from __future__ import annotations

import argparse
import csv
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path


_ALLOWED_XML_10 = re.compile(
    r"[\u0009\u000A\u000D\u0020-\uD7FF\uE000-\uFFFD]"
)


def _xml_escape(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = text.replace('"', "&quot;").replace("'", "&apos;")
    # Strip illegal XML 1.0 chars
    return "".join(ch for ch in text if _ALLOWED_XML_10.match(ch))


_HEADER_RE = re.compile(
    r"^##\s+\[(P[1-5])\](?:\[(反向)\])?\s+(.+?)\s*$",
    re.MULTILINE,
)

_FIELD_RE = re.compile(r"^\[(测试类型|前置条件|测试步骤|预期结果)\]\s*(.*)$", re.MULTILINE)

_NUMBER_TOKEN_RE = re.compile(r"(\d+)\s*[\.．]\s*")


@dataclass(frozen=True)
class Row:
    item: str
    point: str
    priority: str
    negative: str
    title: str
    test_type: str
    test_classification: str
    requirement_id: str
    preconditions: str
    steps: str
    expected: str


MARKDOWN_CASES_DIRNAME = "markdown-testcases"


def _split_cases(text: str) -> list[tuple[str, str]]:
    matches = list(_HEADER_RE.finditer(text))
    if not matches:
        return []

    sections: list[tuple[str, str]] = []
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        sections.append((m.group(0), text[m.end() : end]))
    return sections

def _case_fields(header: str, body: str) -> dict[str, str]:
    m = _HEADER_RE.match(header.strip())
    if not m:
        raise ValueError("Invalid header")

    fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}
    fields["priority"] = m.group(1)
    fields["negative"] = "是" if m.group(2) else "否"
    fields["title"] = m.group(3).strip()
    return fields


def _discover_md_files(root: Path) -> list[Path]:
    files: list[Path] = []

    # Optional Markdown input: accept either root == markdown-testcases or root contains markdown-testcases
    test_case_dir = root
    if root.is_dir() and root.name != MARKDOWN_CASES_DIRNAME:
        candidate = root / MARKDOWN_CASES_DIRNAME
        if candidate.exists() and candidate.is_dir():
            test_case_dir = candidate

    if test_case_dir.is_file() and test_case_dir.suffix.lower() == ".md":
        return [test_case_dir]

    if test_case_dir.is_dir():
        for p in test_case_dir.rglob("*.md"):
            if p.name == "all_cases.md" or p.name == "plan.md":
                continue
            files.append(p)

    return sorted(files)


def _is_csv_first_directory(root: Path) -> bool:
    return root.is_dir() and (root / "_index.csv").exists()


def _read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def _infer_item_point(path: Path) -> tuple[str, str]:
    parts = path.parts
    # Markdown directory path inference: .../markdown-testcases/{ITEM}/{POINT}.md
    if MARKDOWN_CASES_DIRNAME in parts:
        idx = parts.index(MARKDOWN_CASES_DIRNAME)
        if len(parts) >= idx + 3:
            item = parts[idx + 1]
            point = Path(parts[idx + 2]).stem
            return item, point

    if path.parent != path.anchor and path.parent.name:
        return path.parent.name, path.stem

    # Fallback
    return "", path.stem


def _infer_csv_item_point(root: Path, path: Path) -> tuple[str, str]:
    relative = path.relative_to(root)
    parts = relative.parts
    if len(parts) >= 3:
        item = parts[0]
        point = "/".join(parts[1:-1]) or Path(parts[-1]).stem
        return item, point
    return "", path.stem


def _gather_csv_rows(root: Path) -> list[Row]:
    index_path = root / "_index.csv"
    _fieldnames, index_rows = _read_csv_rows(index_path)

    rows: list[Row] = []
    for index_row in index_rows:
        csv_file_path = (index_row.get("CSV File Path") or "").strip()
        if not csv_file_path:
            continue
        feature_csv = root / csv_file_path
        if not feature_csv.exists():
            continue

        item, point = _infer_csv_item_point(root, feature_csv)
        _feature_fields, feature_rows = _read_csv_rows(feature_csv)
        for feature_row in feature_rows:
            rows.append(
                Row(
                    item=item,
                    point=point,
                    priority=(feature_row.get("Priority") or index_row.get("Priority") or "").strip(),
                    negative="否",
                    title=(feature_row.get("Test Summary") or index_row.get("Test Summary") or "").strip(),
                    test_type=(feature_row.get("Test Type") or index_row.get("Test Type") or "").strip(),
                    test_classification=(index_row.get("test_classification") or "").strip(),
                    requirement_id=(feature_row.get("Requirement ID") or index_row.get("Linked Requirement") or "").strip(),
                    preconditions="",
                    steps=(feature_row.get("Action") or "").strip(),
                    expected=(feature_row.get("Result") or "").strip(),
                )
            )

    return rows


def _gather_rows(target: Path) -> list[Row]:
    if _is_csv_first_directory(target):
        return _gather_csv_rows(target)

    rows: list[Row] = []
    for md_path in _discover_md_files(target):
        text = md_path.read_text(encoding="utf-8")
        item, point = _infer_item_point(md_path)

        for header, body in _split_cases(text):
            fields = _case_fields(header, body)
            rows.append(
                Row(
                    item=item,
                    point=point,
                    priority=fields.get("priority", ""),
                    negative=fields.get("negative", ""),
                    title=fields.get("title", ""),
                    test_type=fields.get("测试类型", ""),
                    test_classification="",
                    requirement_id="",
                    preconditions=fields.get("前置条件", ""),
                    steps=fields.get("测试步骤", ""),
                    expected=fields.get("预期结果", ""),
                )
            )

    return rows


def _format_numbered_multiline(text: str) -> str:
    """Convert '1. A。2. B' into multi-line '1. A\n2. B'.

    If the content doesn't look like numbered items, return it unchanged.
    """

    s = (text or "").strip()
    if not s:
        return ""

    s = s.replace("\r\n", "\n").replace("\r", "\n")

    parts = _NUMBER_TOKEN_RE.split(s)
    # parts: [prefix, n1, rest1, n2, rest2, ...]
    if len(parts) < 3:
        return s

    prefix = parts[0].strip()
    if prefix:
        # There is content before the first numbered token; keep original.
        return s

    items: list[str] = []
    it = iter(parts[1:])
    for n_str, rest in zip(it, it, strict=False):
        n_str = (n_str or "").strip()
        rest = (rest or "").strip()
        rest = rest.strip("。 ")
        if not n_str:
            continue
        items.append(f"{n_str}. {rest}".rstrip())

    return "\n".join(items) if items else s


def _wrap_long_text(text: str, *, width: int = 15) -> str:
    """Insert hard line breaks for long single-line text.

    Excel will only show multi-line content when wrapText is enabled *and*
    the cell contains line breaks or the column width forces wrapping.
    Since this exporter doesn't set column widths, we insert line breaks
    directly to make wrapping deterministic.
    """

    s = (text or "").strip()
    if not s:
        return ""

    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for line in s.split("\n"):
        line = line.strip()
        if len(line) <= width:
            lines.append(line)
            continue
        chunks = [line[i : i + width] for i in range(0, len(line), width)]
        lines.append("\n".join(chunks))
    return "\n".join(lines)


def _col_letter(idx0: int) -> str:
    # idx0: 0-based
    idx = idx0 + 1
    letters = ""
    while idx:
        idx, rem = divmod(idx - 1, 26)
        letters = chr(ord("A") + rem) + letters
    return letters


def _xlsx_bytes(rows: list[list[str]]) -> bytes:
    # Build minimal xlsx with inline strings (no sharedStrings).

    WRAP_STYLE_IDX = 1
    WRAP_COLS = {1, 4, 8, 9, 10}  # 0-based: B/E/I/J/K

    def cell_xml(r: int, c: int, v: str) -> str:
        ref = f"{_col_letter(c)}{r}"
        v = _xml_escape(v)

        # Always apply an explicit style so alignment is deterministic.
        # style 0: top-left
        # style 1: top-left + wrapText
        style_idx = 0
        if c in WRAP_COLS and "\n" in v:
            style_idx = WRAP_STYLE_IDX
        style_attr = f' s="{style_idx}"'
        return (
            f'<c r="{ref}" t="inlineStr"{style_attr}>'
            f'<is><t xml:space="preserve">{v}</t></is>'
            "</c>"
        )

    sheet_rows: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells = "".join(cell_xml(r_idx, c_idx, v) for c_idx, v in enumerate(row))
        sheet_rows.append(f'<row r="{r_idx}">{cells}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheetData>{''.join(sheet_rows)}</sheetData>"
        "</worksheet>"
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<sheets>"
        '<sheet name="testcases" sheetId="1" r:id="rId1"/>'
        "</sheets>"
        "</workbook>"
    )

    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="1"><font><sz val="11"/><color theme="1"/><name val="Calibri"/><family val="2"/></font></fonts>'
        '<fills count="2">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment horizontal="left" vertical="center"/>'
        '</xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        '<alignment horizontal="left" vertical="center" wrapText="1"/>'
        '</xf>'
        '</cellXfs>'
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )

    import io

    bio = io.BytesIO()
    with zipfile.ZipFile(bio, mode="w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types_xml)
        z.writestr("_rels/.rels", rels_xml)
        z.writestr("xl/workbook.xml", workbook_xml)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        z.writestr("xl/styles.xml", styles_xml)
        z.writestr("xl/worksheets/sheet1.xml", sheet_xml)

    return bio.getvalue()


def export_xlsx(input_path: Path, output_path: Path) -> None:
    rows = _gather_rows(input_path)

    header = [
        "ITEM",
        "POINT",
        "优先级",
        "反向",
        "用例标题",
        "测试类型",
        "执行分类",
        "需求ID",
        "前置条件",
        "测试步骤",
        "预期结果",
    ]

    table: list[list[str]] = [header]
    for r in rows:
        table.append(
            [
                r.item,
                _wrap_long_text(r.point, width=15),
                r.priority,
                r.negative,
                _wrap_long_text(r.title, width=15),
                r.test_type,
                r.test_classification,
                r.requirement_id,
                _wrap_long_text(r.preconditions, width=15),
                _format_numbered_multiline(r.steps),
                _format_numbered_multiline(r.expected),
            ]
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_xlsx_bytes(table))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export testcase assets to xlsx")
    parser.add_argument(
        "path",
        nargs="?",
        default="test-cases",
        help="Path to test-cases/ directory, markdown-testcases/ directory, or a single .md file",
    )
    parser.add_argument(
        "-o",
        "--output",
        default="test-cases/export.xlsx",
        help="Output .xlsx path",
    )
    args = parser.parse_args(argv)

    input_path = Path(args.path).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    if not input_path.exists():
        print(f"Input not found: {input_path}")
        return 1

    export_xlsx(input_path, output_path)
    print(str(output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
