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


class RunOrchestratorLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("loop/run_orchestrator_loop.py", "qa_run_orchestrator_loop")

    def _make_run_root(self, root: Path, *, failed: int, blocked: int = 0, passed: int = 0, loop_enabled: bool = True, loop_budget: int = 3) -> Path:
        run_root = root / "artifacts" / "20260723-130000"
        _write_json(
            run_root / "_run.json",
            {
                "runId": "20260723-130000",
                "status": "in_progress",
                "stage": "execution-finished",
                "nextAction": "confirm-writeback",
                "createdAt": "2026-07-23T13:00:00Z",
                "config": {
                    "loopEnabled": loop_enabled,
                    "loopBudget": loop_budget,
                },
                "pipeline": {"from": "requirement-analysis", "to": "test-report", "skippedAgents": []},
                "agents": {},
                "loop": {
                    "enabled": loop_enabled,
                    "iteration": 0,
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

    def test_runner_stops_immediately_when_no_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), failed=0, blocked=0, passed=2)

            exit_code = self.script.main([str(run_root), "--loop-enabled", "--loop-budget", "3", "--max-cycles", "3", "--dry-run"])

            self.assertEqual(exit_code, 0)
            state = json.loads((run_root / "loop" / "_state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["decision"]["action"], "stop")
            self.assertEqual(state["decision"]["reason"], "all-failed-tcids-closed")

            history = json.loads((run_root / "loop" / "_history.json").read_text(encoding="utf-8"))
            self.assertEqual(len(history), 1)

    def test_runner_continues_then_stops_on_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), failed=2, blocked=0, passed=0, loop_budget=2)

            exit_code = self.script.main([str(run_root), "--loop-enabled", "--loop-budget", "2", "--max-cycles", "3", "--dry-run"])

            self.assertEqual(exit_code, 0)
            state = json.loads((run_root / "loop" / "_state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["decision"]["action"], "stop")
            self.assertEqual(state["decision"]["reason"], "budget-exhausted")

            history = json.loads((run_root / "loop" / "_history.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(history), 2)


if __name__ == "__main__":
    unittest.main()
