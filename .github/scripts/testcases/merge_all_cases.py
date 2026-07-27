#!/usr/bin/env python3
"""Merge markdown testcase files into a single all_cases.md.

Supported markdown layout:
- Input layout: markdown-testcases/{ITEM}/{POINT}.md
- Output: markdown-testcases/all_cases.md
- Output structure:
    # ITEM
    ## POINT
    (content of POINT.md)

This script serves the optional markdown-testcases input layout.
The primary testcase artifact model in this repository is `test-cases/` CSV-first,
which does not require merge_all_cases.py.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Entry:
    item: str
    point: str
    path: Path


MARKDOWN_CASES_DIRNAME = "markdown-testcases"


def _discover_entries(root: Path) -> list[Entry]:
    entries: list[Entry] = []

    if not root.exists():
        return entries

    # Supported markdown layout:
    # - root/markdown-testcases
    # - direct root already being markdown-testcases
    test_case_dir = root
    if root.is_dir() and root.name != MARKDOWN_CASES_DIRNAME:
        candidate = root / MARKDOWN_CASES_DIRNAME
        if candidate.exists() and candidate.is_dir():
            test_case_dir = candidate

    for item_dir in test_case_dir.iterdir():
        if not item_dir.is_dir():
            continue
        item = item_dir.name
        for md_path in item_dir.glob("*.md"):
            point = md_path.stem
            entries.append(Entry(item=item, point=point, path=md_path))

    return sorted(entries, key=lambda e: (e.item.lower(), e.point.lower()))


def _read_md(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() + "\n"


def merge_all_cases(root: Path, *, output_rel: str = "markdown-testcases/all_cases.md") -> Path:
    entries = _discover_entries(root)

    out_path = (root / output_rel).resolve() if root.name != MARKDOWN_CASES_DIRNAME else (root / "all_cases.md").resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    chunks: list[str] = []

    cur_item: str | None = None
    for e in entries:
        if e.item != cur_item:
            cur_item = e.item
            chunks.append(f"# {cur_item}\n")

        chunks.append(f"## {e.point}\n")
        chunks.append(_read_md(e.path))
        chunks.append("\n")

    out_path.write_text("".join(chunks).rstrip() + "\n", encoding="utf-8")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Merge markdown-testcases/*/*.md into all_cases.md"
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Workspace root (containing markdown-testcases/) or markdown-testcases/ itself",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).expanduser().resolve()
    out_path = merge_all_cases(root)
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
