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


def _write_text(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")


class BuildGraphModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("graph/build_graph_model.py", "qa_build_graph_model")

    def _make_run_root(self, root: Path) -> Path:
        run_root = root / "artifacts" / "20260723-140000"

        _write_json(
            run_root / "requirements" / "_feature_list.json",
            {
                "features": [
                    {"id": "FEAT-1", "sourceRefs": ["JIRA:PROJ-1"]},
                ]
            },
        )

        _write_text(
            run_root / "test-cases" / "_index.csv",
            "TCID,Feature ID,Test Type\nTC-1,FEAT-1,Functional\n",
        )

        _write_text(
            run_root / "execution" / "result.csv",
            "TCID,Status,Evidence,Defect ID\nTC-1,Failed,screenshot.png,BUG-1\n",
        )

        _write_json(
            run_root / "defects" / "_index.json",
            {
                "defects": [
                    {"id": "BUG-1", "affectedTCIDs": ["TC-1"]},
                ]
            },
        )

        _write_json(
            run_root / "reports" / "_manifest.json",
            {
                "reportId": "R-1",
                "traceability": {"reportSection": "Traceability Coverage"},
            },
        )

        _write_json(
            run_root / "loop" / "_history.json",
            [
                {
                    "cycle": 1,
                    "action": "continue",
                    "reason": "failed-tcids-remain",
                    "remainingBudget": 2,
                    "objective": {"failedTcids": 1, "passedTcids": 0, "blockedTcids": 0},
                }
            ],
        )

        return run_root

    def test_build_graph_outputs_expected_nodes_and_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir))
            graph = self.script.build_graph(run_root)

            self.assertIn("nodes", graph)
            self.assertIn("edges", graph)

            node_ids = {node["id"] for node in graph["nodes"]}
            self.assertIn("feature:FEAT-1", node_ids)
            self.assertIn("tcid:TC-1", node_ids)
            self.assertIn("execution:TC-1", node_ids)
            self.assertIn("defect:BUG-1", node_ids)
            self.assertIn("report:R-1", node_ids)
            self.assertIn("loop:1", node_ids)

            edge_types = {(edge["source"], edge["type"], edge["target"]) for edge in graph["edges"]}
            self.assertIn(("feature:FEAT-1", "COVERS", "tcid:TC-1"), edge_types)
            self.assertIn(("tcid:TC-1", "EXECUTED_AS", "execution:TC-1"), edge_types)
            self.assertIn(("execution:TC-1", "FAILS_WITH", "defect:BUG-1"), edge_types)


if __name__ == "__main__":
    unittest.main()
