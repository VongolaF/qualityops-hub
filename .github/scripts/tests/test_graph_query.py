from __future__ import annotations

import importlib.util
import sys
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


class GraphQueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("graph/graph_query.py", "qa_graph_query")

    def _graph_payload(self) -> dict:
        return {
            "nodes": [
                {"id": "feature:FEAT-1", "type": "feature", "label": "FEAT-1", "attrs": {}},
                {"id": "tcid:TC-1", "type": "tcid", "label": "TC-1", "attrs": {}},
                {"id": "execution:TC-1", "type": "execution", "label": "TC-1:Failed", "attrs": {"status": "Failed"}},
                {"id": "defect:BUG-1", "type": "defect", "label": "BUG-1", "attrs": {}},
                {
                    "id": "loop:1",
                    "type": "loop_iteration",
                    "label": "Iteration 1",
                    "attrs": {
                        "action": "continue",
                        "reason": "failed-tcids-remain",
                        "objective": {"failedTcids": 1, "passedTcids": 0, "blockedTcids": 0},
                    },
                },
            ],
            "edges": [
                {"source": "feature:FEAT-1", "target": "tcid:TC-1", "type": "COVERS", "attrs": {}},
                {"source": "tcid:TC-1", "target": "execution:TC-1", "type": "EXECUTED_AS", "attrs": {"status": "Failed"}},
                {"source": "execution:TC-1", "target": "defect:BUG-1", "type": "FAILS_WITH", "attrs": {}},
            ],
        }

    def test_defect_impact(self) -> None:
        result = self.script.query_defect_impact(self._graph_payload(), defect_id="BUG-1")
        self.assertTrue(result["found"])
        self.assertEqual(result["impactedTcids"], ["TC-1"])
        self.assertEqual(result["impactedFeatures"], ["FEAT-1"])

    def test_feature_convergence(self) -> None:
        result = self.script.query_feature_convergence(self._graph_payload(), feature_id="FEAT-1", last_n=5)
        self.assertTrue(result["found"])
        self.assertEqual(result["currentFailedTcids"], ["TC-1"])
        self.assertFalse(result["currentConverged"])
        self.assertEqual(len(result["recentLoopTrend"]), 1)

    def test_high_risk(self) -> None:
        result = self.script.query_high_risk(self._graph_payload(), top_k=3)
        self.assertEqual(result["topK"], 3)
        self.assertGreaterEqual(len(result["items"]), 1)


if __name__ == "__main__":
    unittest.main()
