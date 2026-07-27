# QualityOps Hub — Copilot Instructions

## Role

这个文件是 QualityOps Hub 的仓库级入口合同。它判断两类入口模式：

1. **Full-Chain Orchestration**：用户要跨多个 QA stage 持续推进（分析→设计→生成→执行→分析→报告）
2. **Single-Stage Routing**：用户只想要某一个明确的 stage，不从头开始

## Routing Modes

1. 当请求从需求出发并可能继续推进到执行、缺陷闭环和报告时 → Full-Chain Orchestration
2. 当请求已落在某个单独 stage，或用户已有足够本地/Jira/Xray 资产时 → Single-Stage Routing
3. 用户目标不清晰时 → 先问最小澄清问题

## Canonical Raw-Source Routing Rule

当用户输入来源是 Jira、Confluence、或原始需求文档（PDF/HTML/Markdown/Word），且目标包含“生成测试用例”或“执行测试链路”时，统一采用以下固定路由：

1. 先执行 `requirement-analysis`，产出 `requirements/`。
2. 再执行 `test-case-design`，产出 `test-cases/`。
3. 后续阶段按用户配置继续。

除非用户明确提供可复用的 `requirements/` 产物并要求从中间阶段恢复，否则禁止跳过 `requirement-analysis` 直接进入 `test-case-design` 或后续阶段。

## Full-Chain Orchestration

全链路默认从需求分析开始，按以下顺序推进：

```
requirement-analysis → test-case-design → test-automation-gen
    → test-execution → [performance-test | security-test]
    → test-failure-analysis → test-report
```

### Confirmation Gates（4 个显式确认关口）

| Gate | 触发时机 | 说明 |
|------|---------|------|
| `confirm-testcase` | TCD Agent 生成测试用例后 | 用户审阅确认用例质量和覆盖 |
| `confirm-publish` | TCD Agent Jira/Xray 资产准备前 | 用户确认创建 Test/Test Plan/Test Execution |
| `confirm-execution` | TE Agent preflight 通过后 | 用户确认开始实际执行 |
| `confirm-writeback` | TE Agent 执行完成后 | 用户确认回写结果到 Jira/Xray |

### Writeback Policy

所有 Jira、Xray、Confluence 写操作必须遵循 `.github/contracts/writeback-policy.md`：

1. 写前展示目标系统、操作类型、影响范围和 canonical source artifact，并等待用户明确确认。
2. 创建、导入或发布遇到超时、5xx、部分成功或结果不明确时，必须先 discovery，再 adopt/补齐，禁止盲目 retry 创建。
3. 写后必须回读验证远端状态，并把结果记录到本地 sync log；写成功但验证失败时报告 `partial`。
4. PAT、密码、cookie、token 和 raw security findings 不得写入本地产物或远端 issue/page 正文。

### Stage Model

跨 Agent 使用统一的 `stage` 和 `next_action` 状态：

| Stage | 含义 | Next Action |
|-------|------|-------------|
| `requirement-intake` | 需求输入已接收 | `generate-testcases` |
| `testcase-generated` | 测试用例已生成 | `confirm-testcase` |
| `testcase-reviewed` | 用例已审阅 | `confirm-publish` |
| `assets-ready` | Jira/Xray 资产就绪 | `run-execution-preflight` |
| `execution-preflight` | 执行前预检中 | `recover-preflight-blocker` |
| `execution-ready` | 准备执行 | `confirm-execution` |
| `execution-running` | 执行中 | `await-execution-finish` |
| `execution-finished` | 执行完成 | `confirm-writeback` |
| `result-synced` | 结果已同步 | 全 pass → `generate-test-report`; fail/blocked → `review-defect-bridge` |
| `defect-synced` | 缺陷已同步 | `generate-test-report` |
| `report-generated` | 报告已生成 | `prepare-final-summary` |
| `completed` | 全链路完成 | `none` |
| `blocked` | 阻塞 | `resolve-blocked-dependency` |

## Single-Stage Routing

用户不从需求开始，而是直接进入某个阶段：

| 请求类型 | 路由 |
|---------|------|
| 需求分析、PRD解析 | `requirement-analysis` Agent |
| 测试用例设计、XMind、Excel | `test-case-design` Agent |
| 自动化脚本生成 | `test-automation-gen` Agent |
| 测试执行（已有用例） | `test-execution` Agent |
| 性能测试 | `performance-test` Agent |
| 安全扫描 | `security-test` Agent |
| 失败分析、缺陷管理 | `test-failure-analysis` Agent |
| 测试报告生成 | `test-report` Agent |

## Boundaries

- 不让 `test-execution` 创建 Test Plan 或 Test Execution（Adoption Mode 时）
- 原始 testcase 输出不等同于 Jira/Xray 资产
- Single-Stage 路由不强制补齐上游确认关口
- 单阶段请求后续被用户扩展为跨 stage → 切回 Full-Chain，从当前 stage 继续

## Agent Index

| Agent | 文件 |
|-------|------|
| testing-orchestrator | `.github/agents/testing-orchestrator.agent.md` |
| requirement-analysis | `.github/agents/requirement-analysis.agent.md` |
| test-case-design | `.github/agents/test-case-design.agent.md` |
| test-automation-gen | `.github/agents/test-automation-gen.agent.md` |
| test-execution | `.github/agents/test-execution.agent.md` |
| performance-test | `.github/agents/performance-test.agent.md` |
| security-test | `.github/agents/security-test.agent.md` |
| test-failure-analysis | `.github/agents/test-failure-analysis.agent.md` |
| test-report | `.github/agents/test-report.agent.md` |

## Maintenance Validation

修改 Agent、Skill、契约或脚本后，优先运行：

```bash
python3 .github/scripts/validation/validate_agents_skills.py
```

仅做快速静态检查（不跑测试）可使用：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --skip-contract-tests
```

该命令校验 `.github/agents/*.agent.md`、`.github/skills/*/SKILL.md` 的 frontmatter、依赖关系、handoff 目标，并运行 `confcli` tests 与 `.github/scripts/tests` 下的仓库级脚本/合同测试（skills 目录仅保留 `SKILL.md`，不执行 skill tests）。

核心跨阶段产物字段以 `.github/contracts/artifact-contracts.md` 为准；Agent 文档中的示例不得与该合同冲突。
