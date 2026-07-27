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


class ExportGraphMermaidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.script = _load_module("graph/export_graph_mermaid.py", "qa_export_graph_mermaid")

    def test_export_creates_mermaid_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            graph_path = root / "graph" / "_graph.json"
            output_path = root / "graph" / "_graph.mmd"

            _write_json(
                graph_path,
                {
                    "nodes": [
                        {"id": "feature:FEAT-1", "type": "feature", "label": "FEAT-1", "attrs": {}},
                        {"id": "tcid:TC-1", "type": "tcid", "label": "TC-1", "attrs": {}},
                    ],
                    "edges": [
                        {"source": "feature:FEAT-1", "target": "tcid:TC-1", "type": "COVERS", "attrs": {}},
                    ],
                },
            )

            exit_code = self.script.main([str(graph_path), "--output", str(output_path), "--direction", "LR"])
            self.assertEqual(exit_code, 0)
            self.assertTrue(output_path.exists())

            content = output_path.read_text(encoding="utf-8")
            self.assertIn("flowchart LR", content)
            self.assertIn("covers", content)
            self.assertIn("classDef feature", content)


if __name__ == "__main__":
    unittest.main()
