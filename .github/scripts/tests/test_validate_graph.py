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


class ValidateGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("graph/validate_graph.py", "qa_validate_graph")

    def _make_run_root(self, root: Path, *, broken_edge: bool) -> Path:
        run_root = root / "artifacts" / "20260723-150000"
        graph = {
            "nodes": [
                {"id": "feature:FEAT-1", "type": "feature", "label": "FEAT-1", "attrs": {}},
                {"id": "tcid:TC-1", "type": "tcid", "label": "TC-1", "attrs": {}},
            ],
            "edges": [
                {"source": "feature:FEAT-1", "target": "tcid:TC-1", "type": "COVERS", "attrs": {}},
            ],
        }
        if broken_edge:
            graph["edges"].append(
                {"source": "feature:FEAT-1", "target": "tcid:UNKNOWN", "type": "COVERS", "attrs": {}}
            )

        _write_json(run_root / "graph" / "_graph.json", graph)
        return run_root

    def test_validate_graph_ok(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), broken_edge=False)
            exit_code = self.script.main([str(run_root)])
            self.assertEqual(exit_code, 0)

    def test_validate_graph_fails_for_missing_node_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            run_root = self._make_run_root(Path(tmp_dir), broken_edge=True)
            exit_code = self.script.main([str(run_root)])
            self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
