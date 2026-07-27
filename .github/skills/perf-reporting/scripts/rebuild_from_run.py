#!/usr/bin/env python3
"""Rebuild latest aggregated report from existing JTL history."""

from __future__ import annotations

import argparse
import re
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rebuild latest aggregated report from an existing run history")
    parser.add_argument("--report-root", required=True, help="Report root directory containing History/")
    parser.add_argument("--run-dir", help="Specific run directory to rebuild. Defaults to the latest run_")
    return parser.parse_args()


def load_orchestrator(script_path: Path):
    spec = spec_from_file_location("run_perf_with_history", script_path)
    module = module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def pick_run_dir(report_root: Path, explicit_run_dir: str | None) -> Path:
    if explicit_run_dir:
        run_dir = Path(explicit_run_dir).resolve()
        if not run_dir.is_dir():
            raise SystemExit(f"Run directory not found: {run_dir}")
        return run_dir

    history_root = report_root / "History"
    run_dirs = sorted(path for path in history_root.iterdir() if path.is_dir() and path.name.startswith("run_"))
    if not run_dirs:
        raise SystemExit(f"No run directories found under {history_root}")
    return run_dirs[-1]


def main() -> int:
    args = parse_args()
    report_root = Path(args.report_root).resolve()
    orchestrator = load_orchestrator(Path(__file__).resolve().parent / "run_perf_with_history.py")
    run_dir = pick_run_dir(report_root, args.run_dir)

    concurrencies = []
    for child in run_dir.iterdir():
        if not child.is_dir():
            continue
        match = re.fullmatch(r"C(\d+)", child.name)
        if match:
            concurrencies.append(int(match.group(1)))
    if not concurrencies:
        raise SystemExit(f"No concurrency directories found in {run_dir}")

    overviews = []
    details = []
    error_rows = []
    for concurrency in sorted(concurrencies):
        jtl_path = run_dir / f"C{concurrency}" / f"performance_C{concurrency}.jtl"
        overview, detail_rows, errors = orchestrator.summarize_jtl(jtl_path)
        overview["并发"] = concurrency
        overviews.append(overview)
        for row in detail_rows:
            row["并发"] = concurrency
            details.append(row)
        error_rows.extend(errors)

    overviews.sort(key=lambda row: int(row["并发"]))
    details.sort(key=lambda row: (int(row["并发"]), orchestrator.interface_group_key(str(row["接口标签"])), str(row["接口标签"])))
    error_rows.sort(key=lambda row: int(row["次数"]), reverse=True)
    orchestrator.write_combined_outputs(report_root, run_dir, overviews, details, error_rows)
    print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())