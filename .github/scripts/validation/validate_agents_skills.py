#!/usr/bin/env python3
"""Validate QA agent and skill customization contracts."""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
AGENTS_DIR = REPO_ROOT / ".github" / "agents"
SKILLS_DIR = REPO_ROOT / ".github" / "skills"
REQUIRED_CONTRACTS = [
    REPO_ROOT / ".github" / "contracts" / "writeback-policy.md",
    REPO_ROOT / ".github" / "contracts" / "artifact-contracts.md",
    REPO_ROOT / ".github" / "contracts" / "preflight-contract.md",
]

REQUIRED_CONTRACT_REFERENCES = {
    REPO_ROOT / ".github" / "contracts" / "writeback-policy.md": [
        REPO_ROOT / ".github" / "copilot-instructions.md",
        REPO_ROOT / "README.md",
    ],
    REPO_ROOT / ".github" / "contracts" / "artifact-contracts.md": [
        REPO_ROOT / ".github" / "copilot-instructions.md",
        REPO_ROOT / "README.md",
    ],
    REPO_ROOT / ".github" / "contracts" / "preflight-contract.md": [
        REPO_ROOT / ".github" / "agents" / "testing-orchestrator.agent.md",
        REPO_ROOT / "README.md",
    ],
}

EXPECTED_CONTENT_SNIPPETS = {
    REPO_ROOT / ".github" / "agents" / "test-execution.agent.md": [
        "存在失败或阻塞用例（`failed > 0` 或 `blocked > 0`）",
        "全部通过（`failed == 0` 且 `blocked == 0`）",
    ],
    REPO_ROOT / ".github" / "agents" / "test-case-design.agent.md": [
        "`test-cases/testcases.csv` 与 `test-cases/_index.csv` 是唯一发布来源",
    ],
    REPO_ROOT / ".github" / "agents" / "requirement-analysis.agent.md": [
        "`.docx/.doc` 仅在本机具备可用文本抽取能力时支持",
    ],
    REPO_ROOT / "README.md": [
        "## 依赖矩阵",
        "## 按任务进入",
    ],
    REPO_ROOT / ".github" / "agents" / "performance-test.agent.md": [
        "artifacts/<run-id>/execution/perf-summary.json",
    ],
    REPO_ROOT / ".github" / "agents" / "security-test.agent.md": [
        "artifacts/<run-id>/execution/security-summary.json",
    ],
}


class ValidationError(Exception):
    pass


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = read_text(path)
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise ValidationError(f"{path}: missing YAML frontmatter")

    frontmatter_text = match.group(1)
    for line_number, line in enumerate(frontmatter_text.splitlines(), start=2):
        if re.match(r"^[A-Za-z][A-Za-z0-9_-]*:\s+[A-Za-z][A-Za-z0-9_-]*:\s*$", line):
            raise ValidationError(f"{path}:{line_number}: nested frontmatter mappings must use a new indented line")

    values: dict[str, str] = {}
    for line in frontmatter_text.splitlines():
        if not line or line.startswith(" ") or ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        value = raw_value.strip().strip('"\'')
        values[key.strip()] = value
    return values


def extract_agent_skill_dependencies(path: Path) -> set[str]:
    text = read_text(path)
    match = re.search(r"\| \*\*Skill Dependencies\*\* \|([^|]+)\|", text)
    if not match:
        return set()
    return set(re.findall(r"`([^`]+)`", match.group(1)))


def extract_skill_internal_dependencies(path: Path) -> set[str]:
    text = read_text(path)
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return set()

    dependencies: set[str] = set()
    frontmatter_text = match.group(1)
    for raw_items in re.findall(r"^\s*internal:\s*\[([^\]]*)\]", frontmatter_text, re.M):
        for item in raw_items.split(","):
            name = item.strip().strip('"\'')
            if name:
                dependencies.add(name)
    return dependencies


def extract_agent_handoffs(path: Path) -> set[str]:
    text = read_text(path)
    return set(re.findall(r"^\s+agent:\s*\"?([a-zA-Z0-9_-]+)\"?\s*$", text, re.M))


def extract_declared_subagents(path: Path) -> set[str]:
    text = read_text(path)
    block_match = re.search(r"^agents:\n(.*?)(?:^tools:|^handoffs:|^---)", text, re.S | re.M)
    if not block_match:
        return set()
    return set(re.findall(r"^\s+-\s*\"?([a-zA-Z0-9_-]+)\"?\s*$", block_match.group(1), re.M))


def validate_agents(agent_files: list[Path], skill_names: set[str]) -> list[str]:
    errors: list[str] = []
    agent_names: set[str] = set()

    for path in agent_files:
        try:
            frontmatter = parse_frontmatter(path)
        except ValidationError as exc:
            errors.append(str(exc))
            continue

        expected_name = path.name.removesuffix(".agent.md")
        name = frontmatter.get("name", "")
        description = frontmatter.get("description", "")

        if name != expected_name:
            errors.append(f"{path}: frontmatter name '{name}' must match '{expected_name}'")
        if not description:
            errors.append(f"{path}: description is required")
        if frontmatter.get("user-invocable") != "true":
            errors.append(f"{path}: user-invocable should be true for workflow agents")

        agent_names.add(name)

    for path in agent_files:
        if not path.exists():
            continue
        for dependency in sorted(extract_agent_skill_dependencies(path)):
            if dependency not in skill_names:
                errors.append(f"{path}: unknown skill dependency '{dependency}'")
        for target in sorted(extract_agent_handoffs(path) | extract_declared_subagents(path)):
            if target not in agent_names:
                errors.append(f"{path}: unknown agent target '{target}'")

    return errors


def validate_skills(skill_files: list[Path]) -> tuple[set[str], list[str]]:
    errors: list[str] = []
    skill_names: set[str] = set()
    frontmatter_by_path: dict[Path, dict[str, str]] = {}

    for path in skill_files:
        try:
            frontmatter = parse_frontmatter(path)
        except ValidationError as exc:
            errors.append(str(exc))
            continue

        expected_name = path.parent.name
        name = frontmatter.get("name", "")
        description = frontmatter.get("description", "")

        if name != expected_name:
            errors.append(f"{path}: frontmatter name '{name}' must match folder '{expected_name}'")
        if not description:
            errors.append(f"{path}: description is required")
        if frontmatter.get("user-invocable") not in {"true", "false"}:
            errors.append(f"{path}: user-invocable must be explicitly true or false")
        if frontmatter.get("user-invocable") == "true":
            if not frontmatter.get("argument-hint"):
                errors.append(f"{path}: user-invocable skills must declare argument-hint")
            if "deps" not in frontmatter:
                errors.append(f"{path}: user-invocable skills must declare deps")

        tests_dir = path.parent / "tests"
        if tests_dir.exists():
            errors.append(f"{tests_dir}: skill tests directory is deprecated; keep only SKILL.md in skill folders")

        skill_names.add(name)
        frontmatter_by_path[path] = frontmatter

    for path in frontmatter_by_path:
        for dependency in sorted(extract_skill_internal_dependencies(path)):
            if dependency not in skill_names:
                errors.append(f"{path}: unknown internal skill dependency '{dependency}'")

    return skill_names, errors


def _load_validate_module():
    script_path = REPO_ROOT / ".github" / "scripts" / "testcases" / "validate.py"
    spec = importlib.util.spec_from_file_location("qa_validate_contract_source", script_path)
    if spec is None or spec.loader is None:
        raise ValidationError(f"Unable to load module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _extract_contract_csv_columns(contract_text: str, heading: str) -> list[str]:
    pattern = rf"^## {re.escape(heading)}\n.*?```csv\n([^`]+)\n```"
    match = re.search(pattern, contract_text, re.S | re.M)
    if not match:
        raise ValidationError(f"artifact-contracts.md: missing CSV contract for '{heading}'")
    return [column.strip() for column in match.group(1).strip().split(",")]


def validate_contracts() -> list[str]:
    errors: list[str] = []
    for contract in REQUIRED_CONTRACTS:
        if not contract.exists():
            errors.append(f"{contract}: required contract file is missing")

    for contract, referrers in REQUIRED_CONTRACT_REFERENCES.items():
        if not contract.exists():
            continue
        rel_contract = contract.relative_to(REPO_ROOT).as_posix()
        for referrer in referrers:
            if not referrer.exists():
                errors.append(f"{referrer}: required referrer is missing for {rel_contract}")
                continue
            if rel_contract not in read_text(referrer):
                errors.append(f"{referrer}: must reference {rel_contract}")

    artifact_contract = REPO_ROOT / ".github" / "contracts" / "artifact-contracts.md"
    if artifact_contract.exists():
        try:
            contract_text = read_text(artifact_contract)
            validate_module = _load_validate_module()
            expected_index_columns = _extract_contract_csv_columns(contract_text, "Testcase Index: `test-cases/_index.csv`")
            expected_feature_columns = _extract_contract_csv_columns(contract_text, "Feature Testcase CSV")

            if expected_index_columns != list(validate_module._INDEX_REQUIRED_COLUMNS):
                errors.append("artifact-contracts.md: Testcase Index columns do not match testcases/validate.py _INDEX_REQUIRED_COLUMNS")
            if expected_feature_columns != list(validate_module._FEATURE_REQUIRED_COLUMNS):
                errors.append("artifact-contracts.md: Feature Testcase CSV columns do not match testcases/validate.py _FEATURE_REQUIRED_COLUMNS")
        except ValidationError as exc:
            errors.append(str(exc))

    for path, snippets in EXPECTED_CONTENT_SNIPPETS.items():
        if not path.exists():
            errors.append(f"{path}: required file is missing")
            continue
        text = read_text(path)
        for snippet in snippets:
            if snippet not in text:
                errors.append(f"{path}: missing expected content snippet '{snippet}'")

    return errors


def run_contract_tests() -> int:
    confcli_test_files = sorted((REPO_ROOT / ".github" / "tools" / "confcli" / "tests").glob("test_*.py"))
    for test_file in confcli_test_files:
        print(f"Running {test_file.relative_to(REPO_ROOT)}")
        result = subprocess.run([sys.executable, str(test_file)], cwd=REPO_ROOT, check=False)
        if result.returncode != 0:
            return result.returncode

    script_test_files = sorted((REPO_ROOT / ".github" / "scripts" / "tests").glob("test_*.py"))
    for test_file in script_test_files:
        print(f"Running {test_file.relative_to(REPO_ROOT)}")
        result = subprocess.run([sys.executable, str(test_file)], cwd=REPO_ROOT, check=False)
        if result.returncode != 0:
            return result.returncode

    return 0


def run_graph_validations(run_roots: list[Path]) -> list[str]:
    """Run graph validation for provided run directories.

    Each run root should be an artifacts/<run-id>/ directory.
    """

    errors: list[str] = []
    if not run_roots:
        return errors

    validate_graph_script = REPO_ROOT / ".github" / "scripts" / "graph" / "validate_graph.py"
    if not validate_graph_script.exists():
        return [f"{validate_graph_script}: graph validator script is missing"]

    for raw_root in run_roots:
        run_root = raw_root.expanduser().resolve()
        if not run_root.exists():
            errors.append(f"{run_root}: graph validation run root does not exist")
            continue

        cmd = [
            sys.executable,
            str(validate_graph_script),
            str(run_root),
            "--rebuild",
            "--format",
            "json",
        ]
        result = subprocess.run(cmd, cwd=REPO_ROOT, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            stderr = (result.stderr or "").strip()
            stdout = (result.stdout or "").strip()
            detail = stderr or stdout or "unknown graph validation failure"
            errors.append(f"{run_root}: graph validation failed: {detail}")

    return errors


def discover_recent_run_roots(artifacts_root: Path, *, recent: int, require_loop_history: bool) -> list[Path]:
    """Discover the most recent run directories under artifacts root.

    Discovery strategy:
    - directory entries only
    - sorted by directory name descending (run-id is timestamp-like)
    - keep directories that look like run roots (have _run.json or known stage folders)
    - optional filter: must contain loop/_history.json
    """

    if recent <= 0 or not artifacts_root.exists() or not artifacts_root.is_dir():
        return []

    candidates: list[Path] = [item for item in artifacts_root.iterdir() if item.is_dir()]
    candidates.sort(key=lambda path: path.name, reverse=True)

    result: list[Path] = []
    for candidate in candidates:
        looks_like_run = (
            (candidate / "_run.json").exists()
            or (candidate / "requirements").exists()
            or (candidate / "test-cases").exists()
            or (candidate / "execution").exists()
        )
        has_loop_history = (candidate / "loop" / "_history.json").exists()
        if looks_like_run and (not require_loop_history or has_loop_history):
            result.append(candidate)
        if len(result) >= recent:
            break
    return result


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    unique: list[Path] = []
    for path in paths:
        resolved = path.expanduser().resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(resolved)
    return unique


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-contract-tests", action="store_true", help="Only validate static agent/skill metadata")
    parser.add_argument(
        "--graph-run-root",
        action="append",
        default=[],
        help="Optional artifacts/<run-id>/ path to validate graph artifacts via graph/validate_graph.py (can be repeated)",
    )
    parser.add_argument(
        "--graph-auto-recent",
        type=int,
        default=0,
        help="Automatically discover and validate the most recent N run directories under artifacts root",
    )
    parser.add_argument(
        "--graph-artifacts-root",
        default="artifacts",
        help="Artifacts root used by --graph-auto-recent (default: artifacts)",
    )
    parser.add_argument(
        "--graph-require-loop-history",
        action="store_true",
        help="When used with --graph-auto-recent, only include runs that contain loop/_history.json",
    )
    args = parser.parse_args()

    agent_files = sorted(AGENTS_DIR.glob("*.agent.md"))
    skill_files = sorted(SKILLS_DIR.glob("*/SKILL.md"))

    skill_names, errors = validate_skills(skill_files)
    errors.extend(validate_agents(agent_files, skill_names))
    errors.extend(validate_contracts())

    graph_run_roots = [Path(item) for item in args.graph_run_root]
    if args.graph_auto_recent > 0:
        artifacts_root = Path(args.graph_artifacts_root).expanduser()
        if not artifacts_root.is_absolute():
            artifacts_root = (REPO_ROOT / artifacts_root).resolve()
        graph_run_roots.extend(
            discover_recent_run_roots(
                artifacts_root,
                recent=args.graph_auto_recent,
                require_loop_history=args.graph_require_loop_history,
            )
        )

    graph_run_roots = _dedupe_paths(graph_run_roots)
    errors.extend(run_graph_validations(graph_run_roots))

    if errors:
        print("Agent/skill validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"Validated {len(agent_files)} agents and {len(skill_files)} skills.")

    if not args.skip_contract_tests:
        return run_contract_tests()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())