#!/usr/bin/env python3
"""Update Loop Engineering state for one QA run directory.

This script materializes runtime loop decisions into:
- loop/_state.json
- _run.json (loop section)

It is designed to be called by the orchestrator after execution/failure-analysis
steps so loop behavior is deterministic and auditable.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _count_tcids(summary: dict[str, Any], keys: list[str]) -> int:
    for key in keys:
        value = summary.get(key)
        if isinstance(value, list):
            return len(value)
        if isinstance(value, int):
            return value
    return 0


def _extract_counts(execution_summary: dict[str, Any], feedback: dict[str, Any]) -> tuple[int, int, int]:
    objective = feedback.get("objective") if isinstance(feedback, dict) else {}
    if not isinstance(objective, dict):
        objective = {}

    failed = _as_int(
        objective.get("failedTcids"),
        _count_tcids(execution_summary, ["failedTcids", "failed_tcids", "failed"]) or _as_int(execution_summary.get("failed")),
    )
    blocked = _count_tcids(execution_summary, ["blockedTcids", "blocked_tcids", "blocked"]) or _as_int(execution_summary.get("blocked"))
    passed = _count_tcids(execution_summary, ["passedTcids", "passed_tcids", "passed"]) or _as_int(execution_summary.get("passed"))
    return failed, blocked, passed


def _compute_retest_pass_rate(feedback: dict[str, Any], passed: int, failed: int, blocked: int) -> float:
    objective = feedback.get("objective") if isinstance(feedback, dict) else {}
    if isinstance(objective, dict) and objective.get("retestPassRate") is not None:
        try:
            return float(objective["retestPassRate"])
        except (TypeError, ValueError):
            pass

    denominator = passed + failed + blocked
    if denominator <= 0:
        return 1.0
    return round(passed / denominator, 4)


@dataclass
class Decision:
    action: str
    reason: str
    triggered_by: list[str]


def _make_decision(
    *,
    loop_enabled: bool,
    iteration: int,
    budget: int,
    failed: int,
    blocked: int,
    retest_pass_rate: float,
    min_retest_pass_rate: float,
    continue_hint: bool | None,
) -> Decision:
    if not loop_enabled:
        return Decision("stop", "loop-disabled", ["loopEnabled=false"])

    if iteration >= budget:
        return Decision("stop", "budget-exhausted", ["iteration >= budget"])

    if failed + blocked == 0:
        return Decision("stop", "all-failed-tcids-closed", ["failedTcids == 0", "blockedTcids == 0"])

    if min_retest_pass_rate > 0 and retest_pass_rate >= min_retest_pass_rate:
        return Decision("stop", "retest-pass-rate-threshold-reached", ["retestPassRate >= threshold"])

    if continue_hint is False:
        return Decision("stop", "feedback-stop", ["continueLoop=false"])

    return Decision("continue", "failed-tcids-remain", ["failedTcids > 0", "remainingBudget > 0"])


def update_loop_state(
    run_root: Path,
    *,
    loop_enabled: bool,
    budget: int,
    iteration: int | None,
    advance_iteration: bool,
    entry_stage: str,
    min_retest_pass_rate: float,
    sync_run_json: bool,
) -> int:
    run_json_path = run_root / "_run.json"
    loop_state_path = run_root / "loop" / "_state.json"
    execution_summary_path = run_root / "execution" / "_summary_stats.json"
    loop_feedback_path = run_root / "defects" / "_loop_feedback.json"

    run_payload = _read_json(run_json_path, {})
    if not isinstance(run_payload, dict):
        run_payload = {}

    run_loop = run_payload.get("loop") if isinstance(run_payload.get("loop"), dict) else {}
    existing_iteration = _as_int(run_loop.get("iteration"), 0)

    if iteration is None:
        resolved_iteration = existing_iteration + 1 if advance_iteration else existing_iteration
    else:
        resolved_iteration = max(0, iteration)

    resolved_budget = max(1, budget)

    execution_summary = _read_json(execution_summary_path, {})
    if not isinstance(execution_summary, dict):
        execution_summary = {}

    feedback = _read_json(loop_feedback_path, {})
    if not isinstance(feedback, dict):
        feedback = {}

    failed, blocked, passed = _extract_counts(execution_summary, feedback)
    retest_pass_rate = _compute_retest_pass_rate(feedback, passed, failed, blocked)

    continue_hint = feedback.get("continueLoop") if "continueLoop" in feedback else None
    if continue_hint is not None:
        continue_hint = bool(continue_hint)

    decision = _make_decision(
        loop_enabled=loop_enabled,
        iteration=resolved_iteration,
        budget=resolved_budget,
        failed=failed,
        blocked=blocked,
        retest_pass_rate=retest_pass_rate,
        min_retest_pass_rate=min_retest_pass_rate,
        continue_hint=continue_hint,
    )

    remaining_budget = max(0, resolved_budget - resolved_iteration)
    status = "running" if decision.action == "continue" else ("budget_exhausted" if decision.reason == "budget-exhausted" else "stopped")
    next_stage = "test-failure-analysis" if decision.action == "continue" else "test-report"

    state = {
        "generatedAt": _utc_now(),
        "enabled": loop_enabled,
        "iteration": resolved_iteration,
        "budget": resolved_budget,
        "remainingBudget": remaining_budget,
        "entryStage": entry_stage,
        "nextStage": next_stage,
        "stopRule": {
            "failedTcidsMustBeZero": True,
            "iterationLessThanBudget": True,
            "minRetestPassRate": min_retest_pass_rate,
        },
        "decision": {
            "action": decision.action,
            "reason": decision.reason,
            "triggeredBy": decision.triggered_by,
        },
        "objective": {
            "failedTcids": failed,
            "blockedTcids": blocked,
            "passedTcids": passed,
            "retestPassRate": retest_pass_rate,
        },
    }
    _write_json(loop_state_path, state)

    if sync_run_json:
        run_payload["loop"] = {
            "enabled": loop_enabled,
            "iteration": resolved_iteration,
            "budget": resolved_budget,
            "status": status,
            "stopReason": decision.reason if decision.action == "stop" else "none",
            "objectiveSnapshot": {
                "failedTcids": failed,
                "blockedTcids": blocked,
                "retestPassRate": retest_pass_rate,
            },
        }
        # Keep existing stage unless caller owns stage transitions.
        run_payload["nextAction"] = "loop-continue-failure-analysis" if decision.action == "continue" else "generate-test-report"
        _write_json(run_json_path, run_payload)

    print(
        json.dumps(
            {
                "status": "ok",
                "loopStatePath": str(loop_state_path),
                "action": decision.action,
                "reason": decision.reason,
                "iteration": resolved_iteration,
                "budget": resolved_budget,
                "failedTcids": failed,
                "blockedTcids": blocked,
                "retestPassRate": retest_pass_rate,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Update loop state for a QA run directory")
    parser.add_argument("run_root", help="Path to artifacts/<run-id>/")
    parser.add_argument("--loop-enabled", action="store_true", help="Enable loop mode")
    parser.add_argument("--loop-disabled", action="store_true", help="Disable loop mode explicitly")
    parser.add_argument("--budget", type=int, default=1, help="Maximum loop iterations (default: 1)")
    parser.add_argument("--iteration", type=int, help="Override current loop iteration")
    parser.add_argument("--advance-iteration", action="store_true", help="Increment existing iteration when --iteration is not set")
    parser.add_argument("--entry-stage", default="execution-finished", help="Entry stage for this loop decision")
    parser.add_argument(
        "--min-retest-pass-rate",
        type=float,
        default=0.0,
        help="Optional stop threshold; stop when retestPassRate >= threshold",
    )
    parser.add_argument("--no-sync-run-json", action="store_true", help="Do not update _run.json")
    args = parser.parse_args(argv)

    run_root = Path(args.run_root).expanduser().resolve()
    if not run_root.exists():
        print(json.dumps({"status": "error", "message": f"Run directory not found: {run_root}"}, ensure_ascii=False))
        return 1

    if args.loop_enabled and args.loop_disabled:
        print(json.dumps({"status": "error", "message": "Cannot set both --loop-enabled and --loop-disabled"}, ensure_ascii=False))
        return 1

    run_payload = _read_json(run_root / "_run.json", {})
    config = run_payload.get("config") if isinstance(run_payload, dict) and isinstance(run_payload.get("config"), dict) else {}

    default_enabled = bool(config.get("loopEnabled", False))
    loop_enabled = True if args.loop_enabled else (False if args.loop_disabled else default_enabled)

    default_budget = _as_int(config.get("loopBudget"), args.budget)
    budget = max(1, args.budget if args.budget != 1 or "loopBudget" not in config else default_budget)

    return update_loop_state(
        run_root,
        loop_enabled=loop_enabled,
        budget=budget,
        iteration=args.iteration,
        advance_iteration=args.advance_iteration,
        entry_stage=args.entry_stage,
        min_retest_pass_rate=max(0.0, args.min_retest_pass_rate),
        sync_run_json=not args.no_sync_run_json,
    )


if __name__ == "__main__":
    raise SystemExit(main())
