#!/usr/bin/env python3
"""Run a lightweight TE/FA/Loop orchestration cycle for one QA run directory.

This script provides a single command entrypoint that can:
1) optionally execute TE and FA shell commands per cycle
2) compute/update loop state through update_loop_state.py
3) stop deterministically when loop decision says stop

It is intentionally implementation-agnostic: TE/FA can be driven by any existing
pipeline command as long as they update artifacts under artifacts/<run-id>/.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _load_update_loop_state_module(scripts_dir: Path):
    script_path = scripts_dir / "update_loop_state.py"
    spec = importlib.util.spec_from_file_location("qa_update_loop_state_runtime", script_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@dataclass
class CommandResult:
    command: str
    return_code: int


def _render_command(template: str, run_root: Path, iteration: int, stage: str) -> str:
    return template.format(run_root=str(run_root), iteration=iteration, stage=stage)


def _run_shell(command: str, cwd: Path) -> CommandResult:
    proc = subprocess.run(command, shell=True, cwd=str(cwd), check=False)
    return CommandResult(command=command, return_code=proc.returncode)


def _append_history(run_root: Path, entry: dict[str, Any]) -> None:
    history_path = run_root / "loop" / "_history.json"
    history = _read_json(history_path, [])
    if not isinstance(history, list):
        history = []
    history.append(entry)
    _write_json(history_path, history)


def run_orchestrator_loop(
    run_root: Path,
    *,
    max_cycles: int,
    loop_enabled: bool,
    loop_budget: int,
    min_retest_pass_rate: float,
    te_command: str | None,
    fa_command: str | None,
    dry_run: bool,
) -> int:
    scripts_dir = Path(__file__).resolve().parent
    loop_module = _load_update_loop_state_module(scripts_dir)

    summary: dict[str, Any] = {
        "status": "ok",
        "runRoot": str(run_root),
        "cyclesRequested": max_cycles,
        "cyclesExecuted": 0,
        "finalAction": "unknown",
        "finalReason": "unknown",
        "historyPath": str(run_root / "loop" / "_history.json"),
    }

    for cycle in range(1, max_cycles + 1):
        if te_command:
            rendered = _render_command(te_command, run_root, cycle, "test-execution")
            if not dry_run:
                te_result = _run_shell(rendered, cwd=run_root)
                if te_result.return_code != 0:
                    summary.update(
                        {
                            "status": "failed",
                            "failedAt": "test-execution",
                            "failedCycle": cycle,
                            "failedCommand": te_result.command,
                            "returnCode": te_result.return_code,
                        }
                    )
                    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
                    return 1

        if fa_command:
            rendered = _render_command(fa_command, run_root, cycle, "test-failure-analysis")
            if not dry_run:
                fa_result = _run_shell(rendered, cwd=run_root)
                if fa_result.return_code != 0:
                    summary.update(
                        {
                            "status": "failed",
                            "failedAt": "test-failure-analysis",
                            "failedCycle": cycle,
                            "failedCommand": fa_result.command,
                            "returnCode": fa_result.return_code,
                        }
                    )
                    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
                    return 1

        loop_module.update_loop_state(
            run_root,
            loop_enabled=loop_enabled,
            budget=loop_budget,
            iteration=None,
            advance_iteration=True,
            entry_stage="execution-finished",
            min_retest_pass_rate=min_retest_pass_rate,
            sync_run_json=True,
        )

        state = _read_json(run_root / "loop" / "_state.json", {})
        decision = state.get("decision") if isinstance(state, dict) else {}
        action = decision.get("action", "stop")
        reason = decision.get("reason", "unknown")

        _append_history(
            run_root,
            {
                "cycle": cycle,
                "action": action,
                "reason": reason,
                "iteration": state.get("iteration"),
                "remainingBudget": state.get("remainingBudget"),
                "objective": state.get("objective"),
            },
        )

        summary["cyclesExecuted"] = cycle
        summary["finalAction"] = action
        summary["finalReason"] = reason

        if action != "continue":
            break

    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run unified TE/FA/loop orchestration for one run directory")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/")
    parser.add_argument("--max-cycles", type=int, default=1, help="Maximum orchestration cycles to run (default: 1)")
    parser.add_argument("--loop-enabled", action="store_true", help="Enable loop mode")
    parser.add_argument("--loop-budget", type=int, default=1, help="Maximum loop iteration budget (default: 1)")
    parser.add_argument("--min-retest-pass-rate", type=float, default=0.0, help="Stop threshold for retest pass rate")
    parser.add_argument("--te-command", help="Shell command template for test execution step")
    parser.add_argument("--fa-command", help="Shell command template for failure analysis step")
    parser.add_argument("--dry-run", action="store_true", help="Skip TE/FA command execution and only run loop decision updates")
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(json.dumps({"status": "error", "message": f"Run directory not found: {run_root}"}, ensure_ascii=False))
        return 1

    if args.max_cycles <= 0:
        print(json.dumps({"status": "error", "message": "--max-cycles must be > 0"}, ensure_ascii=False))
        return 1

    run_payload = _read_json(run_root / "_run.json", {})
    config = run_payload.get("config") if isinstance(run_payload, dict) and isinstance(run_payload.get("config"), dict) else {}

    loop_enabled = bool(args.loop_enabled or config.get("loopEnabled", False))
    loop_budget = max(1, int(args.loop_budget or config.get("loopBudget", 1)))

    return run_orchestrator_loop(
        run_root,
        max_cycles=args.max_cycles,
        loop_enabled=loop_enabled,
        loop_budget=loop_budget,
        min_retest_pass_rate=max(0.0, args.min_retest_pass_rate),
        te_command=args.te_command,
        fa_command=args.fa_command,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    raise SystemExit(main())
