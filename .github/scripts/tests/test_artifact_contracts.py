from __future__ import annotations

from pathlib import Path
import unittest


def _normalized_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")


class ArtifactContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.contract_file = Path(__file__).resolve().parents[2] / "contracts" / "artifact-contracts.md"

    def test_contract_defines_perf_summary_artifact(self) -> None:
        content = _normalized_text(self.contract_file)

        self.assertIn("## Performance Summary: `execution/perf-summary.json`", content)
        self.assertIn("| `passed` | number | Count of passed performance scenarios |", content)
        self.assertIn("| `throughput` | string | Requests per second summary |", content)
        self.assertIn("artifacts/<run-id>/execution/perf-summary.json", content)

    def test_contract_defines_security_summary_artifact(self) -> None:
        content = _normalized_text(self.contract_file)

        self.assertIn("## Security Summary: `execution/security-summary.json`", content)
        self.assertIn("| `confirmed` | number | Count of confirmed findings |", content)
        self.assertIn("| `warnings` | array | Non-blocking caveats and coverage limits |", content)
        self.assertIn("artifacts/<run-id>/execution/security-summary.json", content)

    def test_contract_defines_lifecycle_status_semantics(self) -> None:
        content = _normalized_text(self.contract_file)

        self.assertIn("## Lifecycle Status Semantics", content)
        self.assertIn("| `completed` | Stage finished successfully with no blocking gaps |", content)
        self.assertIn("| `partial` | Stage produced usable output with warnings or degraded fallback |", content)
        self.assertIn("| `blocked` | Stage cannot continue without human or environment intervention |", content)


if __name__ == "__main__":
    unittest.main()