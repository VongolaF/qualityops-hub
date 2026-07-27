from __future__ import annotations

import importlib.util
import json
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


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


class UpdateLoopStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("loop/update_loop_state.py", "qa_update_loop_state")

    def _make_run_root(self, root: Path, *, failed: int, blocked: int = 0, passed: int = 0, loop_enabled: bool = True, loop_budget: int = 3, iteration: int = 0) -> Path:
        run_root = root / "artifacts" / "20260723-120000"
        _write_json(
            run_root / "_run.json",
            {
                "runId": "20260723-120000",
                "status": "in_progress",
                "stage": "execution-finished",
                "nextAction": "confirm-writeback",
                "createdAt": "2026-07-23T12:00:00Z",
                "config": {
                    "loopEnabled": loop_enabled,
                    "loopBudget": loop_budget,
                },
                "pipeline": {"from": "requirement-analysis", "to": "test-report", "skippedAgents": []},
                "agents": {},
                "loop": {
                    "enabled": loop_enabled,
                    "iteration": iteration,
                    "budget": loop_budget,
                    "status": "idle",
                    "stopReason": "none",
                    "objectiveSnapshot": {"failedTcids": failed, "blockedTcids": blocked, "retestPassRate": 0.0},
                },
            },
        )
        _write_json(
            run_root / "execution" / "_summary_stats.json",
            {
                "failed": failed,
                "blocked": blocked,
                "passed": passed,
            },
        )
        return run_root

    def test_continue_when_failures_remain_and_budget_available(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), failed=2, passed=1, iteration=0, loop_budget=3)

            exit_code = self.script.main([str(run_root), "--loop-enabled", "--budget", "3", "--advance-iteration"])

            self.assertEqual(exit_code, 0)
            loop_state = json.loads((run_root / "loop" / "_state.json").read_text(encoding="utf-8"))
            self.assertEqual(loop_state["decision"]["action"], "continue")
            self.assertEqual(loop_state["nextStage"], "test-failure-analysis")
            self.assertEqual(loop_state["iteration"], 1)

            run_json = json.loads((run_root / "_run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_json["loop"]["status"], "running")
            self.assertEqual(run_json["nextAction"], "loop-continue-failure-analysis")

    def test_stop_when_failures_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), failed=0, blocked=0, passed=3, iteration=1, loop_budget=3)

            exit_code = self.script.main([str(run_root), "--loop-enabled", "--budget", "3"])

            self.assertEqual(exit_code, 0)
            loop_state = json.loads((run_root / "loop" / "_state.json").read_text(encoding="utf-8"))
            self.assertEqual(loop_state["decision"]["action"], "stop")
            self.assertEqual(loop_state["decision"]["reason"], "all-failed-tcids-closed")
            self.assertEqual(loop_state["nextStage"], "test-report")

    def test_stop_when_budget_exhausted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), failed=2, blocked=0, passed=0, iteration=3, loop_budget=3)

            exit_code = self.script.main([str(run_root), "--loop-enabled", "--budget", "3"])

            self.assertEqual(exit_code, 0)
            loop_state = json.loads((run_root / "loop" / "_state.json").read_text(encoding="utf-8"))
            self.assertEqual(loop_state["decision"]["action"], "stop")
            self.assertEqual(loop_state["decision"]["reason"], "budget-exhausted")

            run_json = json.loads((run_root / "_run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_json["loop"]["status"], "budget_exhausted")


if __name__ == "__main__":
    unittest.main()
