from __future__ import annotations

from pathlib import Path
import unittest


def _normalized_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")


class AgentContentContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        cls.test_execution_agent = repo_root / "agents" / "test-execution.agent.md"
        cls.requirement_analysis_agent = repo_root / "agents" / "requirement-analysis.agent.md"
        cls.artifact_contracts = repo_root / "contracts" / "artifact-contracts.md"

    def test_execution_agent_routes_blocked_results_to_failure_analysis(self) -> None:
        content = _normalized_text(self.test_execution_agent)

        self.assertIn("存在失败或阻塞用例（`failed > 0` 或 `blocked > 0`）", content)
        self.assertIn("全部通过（`failed == 0` 且 `blocked == 0`）", content)

    def test_requirement_analysis_documents_conditional_word_support(self) -> None:
        content = _normalized_text(self.requirement_analysis_agent)

        self.assertIn("`.docx/.doc` 仅在本机具备可用文本抽取能力时支持", content)
        self.assertIn("textutil -convert html input.docx -output output.html", content)

    def test_artifact_contracts_define_blocked_partial_completed_semantics(self) -> None:
        content = _normalized_text(self.artifact_contracts)

        self.assertIn("## Lifecycle Status Semantics", content)
        self.assertIn("| `completed` | Stage finished successfully with no blocking gaps |", content)
        self.assertIn("| `partial` | Stage produced usable output with warnings or degraded fallback |", content)
        self.assertIn("| `blocked` | Stage cannot continue without human or environment intervention |", content)
        self.assertIn("`blocked` must not use forward-progress `nextAction` values", content)


if __name__ == "__main__":
    unittest.main()