# QualityOps Hub

基于 Copilot Agent 的端到端 QA 编排平台，覆盖从需求分析到测试报告生成的完整质量流程。

---

## 快速开始

### 前提

- 使用 **VS Code + Copilot** 或 **Claude Code**
- 有 Jira 账号和 Personal Access Token (PAT)

### 依赖矩阵

| 能力/阶段 | 必需工具 | 说明 |
|-----------|---------|------|
| 全链路基础 | Python 3 | 运行 `.github/scripts/**` 与本地工具脚本 |
| Jira / Xray | `jira-cli` | Jira 查询、Xray 资产联动、缺陷回写 |
| Confluence | `confcli` | 模板读取、报告预览与发布 |
| 需求分析（PDF/HTML/MD） | Python 3 + 本地文件读取能力 | Markdown/HTML/PDF 为主输入路径 |
| 需求分析（Word） | 额外文档抽取能力 | 若输入 `.docx/.doc`，需要本机具备可用的文本提取方案；否则先转换为 `.md/.html/.pdf` |
| 自动化生成 / UI 执行 | Playwright / Node.js | 生成或运行 Playwright 测试时需要 |
| 性能测试 | JMeter | 仅 `performance-test` 阶段需要 |
| 本地环境执行 | 可启动的被测服务 | 如 `localhost:8080`，并通过健康检查 |

### Step 1：一次性配置

#### macOS / Linux

```bash
# 1. 创建凭证文件
cp .env.example .env

# 2. 编辑 .env，填入你的 Jira 和 Confluence 信息
# 至少填写：JIRA_BASE_URL, JIRA_PAT, JIRA_USER_EMAIL,
#           CONFLUENCE_BASE_URL, CONFLUENCE_PAT
# 说明：confcli 读取 CONFLUENCE_URL / CONFLUENCE_PERSONAL_TOKEN，
#       .env.example 已通过别名映射到上述变量

# 3. 安装 Jira CLI
brew install ankitpokhrel/jira-cli/jira-cli

# 4. 安装 confcli（Confluence CLI，本仓库内置源码）
bash .github/tools/confcli/setup.sh

# 5. 初始化 Jira CLI 配置（首次使用或 ~/.config/.jira/.config.yml 不存在时执行）
source .env && \
export JIRA_API_TOKEN="$JIRA_PERSONAL_TOKEN" && \
export JIRA_AUTH_TYPE=bearer && \
jira init
```

#### Windows PowerShell

```powershell
# 1. 创建凭证文件
Copy-Item .env.example .env

# 2. 编辑 .env，填入你的 Jira 和 Confluence 信息
# 至少填写：JIRA_BASE_URL, JIRA_PAT, JIRA_USER_EMAIL,
#           CONFLUENCE_BASE_URL, CONFLUENCE_PAT

# 3. 安装 Jira CLI（任选一种）
winget install ankitpokhrel.jira-cli
# scoop install jira-cli

# 4. 安装 confcli
powershell -ExecutionPolicy Bypass -File .github/tools/confcli/setup.ps1

# 5. 载入 .env 到当前进程
Get-Content .env | ForEach-Object {
  if ($_ -match '^(?!#)([^=]+)=(.*)$') {
    [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
  }
}

# 6. 初始化 Jira CLI 配置
$env:JIRA_API_TOKEN = $env:JIRA_PERSONAL_TOKEN
$env:JIRA_AUTH_TYPE = 'bearer'
jira init
```

说明：

- `jira-cli` 用于 Jira / Xray 的读取与写回。
- `confcli` 用于 Confluence 页面读取、预览和发布；相关能力依赖 `CONFLUENCE_URL` 与 `CONFLUENCE_PERSONAL_TOKEN`（可由 `.env.example` 中的别名自动映射）。
- `.github/tools/confcli/.venv` 是本地重建产物，不作为仓库资产保留；需要时直接重新执行 `bash .github/tools/confcli/setup.sh`。
- 安装完成后可用 `jira version` 与下列命令检查是否可用：macOS / Linux 使用 `.github/tools/confcli/.venv/bin/confcli --help`，Windows PowerShell 使用 `.github/tools/confcli/.venv/Scripts/confcli.exe --help`。
- Word 文档建议优先先转为 `.md/.html/.pdf` 后再输入；macOS 可用 `textutil -convert html input.docx -output output.html`，Windows 可用 Office 或 LibreOffice 另存为 PDF/HTML。

### 按任务进入

| 你的目标 | 推荐入口 |
|----------|----------|
| 从 Jira / PRD 生成测试用例 | `requirement-analysis` → `test-case-design` |
| 已有 `requirements/`，只想出用例 | `test-case-design` |
| 已有 `test-cases/`，只想执行 | `test-execution` |
| 只做性能专项 | `performance-test` |
| 只做安全专项 | `security-test` |
| 已有 `execution/`，只想分析失败 | `test-failure-analysis` |
| 已有执行结果，直接出报告 | `test-report` |
| 不想自己拆阶段，直接跑全链路 | `testing-orchestrator` |

建议：

- 初次使用且来源是 Jira / PRD / 文档时，默认从 `testing-orchestrator` 或 `requirement-analysis` 开始。
- 只有在你已经有上游产物时，再直接进入中间阶段。

### Step 2：开始使用

在 Copilot 对话中直接说：

```
分析 PROJ-123 这个 User Story，帮我生成测试用例
```

就这么简单。系统会自动完成需求分析 → 用例设计，输出 CSV 测试用例和脑图。

### Prompt 模板

如果你希望复用固定输入结构，而不是每次自由描述，可以直接使用仓库内置的 prompt 模板：

- 全链路入口：`.github/prompts/full-chain-from-raw-source.prompt.md`
- 单阶段入口：需求分析、用例设计、自动化生成、测试执行、性能测试、安全扫描、失败分析、测试报告
- 模板说明与示例：`.github/prompts/README.md`

推荐场景：

- 想把一次操作交给别人稳定复现
- 想降低对话歧义，明确可选参数
- 想把常用任务沉淀成团队统一输入格式

### 路由决策

| 输入来源 | 用户目标 | 默认路由 |
|---------|----------|----------|
| Jira / Confluence / PRD / PDF / HTML / Markdown | 生成测试用例或执行测试链路 | `requirement-analysis` → `test-case-design` → 后续阶段 |
| 已有 `requirements/` | 设计测试用例 | `test-case-design` |
| 已有 `test-cases/` | 执行测试 | `test-execution` |
| 已有 `execution/` | 分析失败或生成报告 | `test-failure-analysis` 或 `test-report` |

Jira、Xray、Confluence 的创建、更新、发布、附件上传等写操作统一遵循 `.github/contracts/writeback-policy.md`：写前确认、失败先 discovery、写后回读验证。

### 维护校验

修改 Agent、Skill、合同或脚本后运行：

```bash
python3 .github/scripts/validation/validate_agents_skills.py
```

若需同时校验某次运行产物的 Graph 质量，可在统一入口增加参数：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --graph-run-root artifacts/<run-id>/
```

也可自动扫描最近 N 个 run：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --graph-auto-recent 3
```

可选自定义 artifacts 根目录：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --graph-auto-recent 3 --graph-artifacts-root artifacts
```

如果只想做快速静态检查（不跑测试用例）：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --skip-contract-tests
```

如果只想校验带回路历史的 run（要求存在 `loop/_history.json`）：

```bash
python3 .github/scripts/validation/validate_agents_skills.py --graph-auto-recent 3 --graph-require-loop-history
```

该命令会校验 frontmatter、agent/skill 依赖、handoff 目标，并运行 `confcli` tests 与 `.github/scripts/tests` 下的仓库级脚本/合同测试（skills 目录仅保留 `SKILL.md`，不执行 skill tests）。

跨阶段产物字段以 `.github/contracts/artifact-contracts.md` 为准；Jira/Xray/Confluence 写操作以 `.github/contracts/writeback-policy.md` 为准。
编排器启动前的预检结果以 `.github/contracts/preflight-contract.md` 为准，写入 `artifacts/<run-id>/config/_preflight.json`。

### 错误恢复

| 场景 | 处理方式 |
|------|----------|
| preflight `blocked` | 查看 `artifacts/<run-id>/config/_preflight.json`，补齐 `missingInputs`、`missingConfigs` 或 `missingArtifacts` 后恢复同一 Run ID |
| Jira/Xray/Confluence 写操作超时或 5xx | 不直接重试创建；按 `.github/contracts/writeback-policy.md` 先 discovery，再 adopt/补齐 |
| Agent 执行中断 | 使用 `恢复 <run-id> 的运行`，编排器读取 `_run.json` 从第一个未完成 Agent 继续 |
| `_run.json` 损坏 | 扫描 artifact 目录尝试重建；无法重建时从 `requirement-analysis` 重新开始 |
| 测试执行环境不可达 | TE 生成 Blocked 结果和报告，修复环境后用 `retryFailed=true` 或指定 TCID 复测 |

### 进阶用法

```
# 多源输入
分析 spec.md 和 PROJ-789，结合 Confluence 上的 PRD 页面，生成测试用例

# 部分执行
基于 requirements/ 设计用例 → 导出 → 在 staging 环境执行 P0

# 断点恢复
恢复 20260604-143000 的运行，从失败点继续
```

> 完整用法见下方各 Agent 使用指南。

---

## 架构

```mermaid
flowchart TB
  IN[spec.md / Jira / Confluence / GitHub]

  ORCH[testing-orchestrator<br/>全链路编排 · 断点恢复]
  RA[RA<br/>需求分析<br/>Jira / Confluence / GitHub / Pages]
  TCD[TCD<br/>用例设计<br/>等价类/边界值 · ISO 25010<br/>CSV/XMind · Excel 导出 · validate 校验]
  TAG[TAG<br/>脚本生成<br/>Playwright UI + API · Jest · Pact 契约 · Page Object]
  TE[TE<br/>测试执行<br/>localhost 启动 · 健康检查/关闭<br/>失败 → 快速创建 Jira Defect]

  FUNC[Functional<br/>Playwright 执行（UI + API 联动）<br/>Pact 提供者验证]
  PERF[performance-test<br/>JMeter 管道<br/>预检 → 运行 → 报告 → 历史]
  SEC[security-test<br/>TC-01/02/03<br/>Swagger/Actuator · 反射型 XSS]

  FA[FA<br/>失败分析<br/>RCA · SOP 路由 · Jira Defect]
  TR[TR<br/>测试报告<br/>8阶段生命周期 · Confluence 发布]

  IN --> ORCH
  ORCH --> RA
  ORCH --> TCD
  ORCH --> TAG
  RA --> TCD
  TCD --> TAG
  TAG --> TE

  TE --> FUNC
  TE --> PERF
  TE --> SEC

  FUNC --> FA
  PERF --> FA
  SEC --> FA
  FA --> TR
```

## Agent 流水线

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| **requirement-analysis** | 多源需求解析（spec.md/Jira/Confluence/PDF/HTML/GitHub/Pages 抓取） | `config/_input_config.json` | `requirements/` |
| **test-case-design** | 等价类/边界值 + ISO 25010 + 发布异常恢复 + discovery-before-retry | `requirements/` | `test-cases/` |
| **test-automation-gen** | Playwright(UI+API)/Jest/Pact + Page Object + OpenAPI 驱动 | `test-cases/` | `automation/` |
| **test-execution** | 三路路由 + 双模式 + Discovery States + 快速缺陷 + 契约验证 + Per-Batch 门禁 | `test-cases/` | `execution/` |
| **performance-test** | JMeter 管道（预检→运行→报告→历史） | TE 路由 | `performance-testing/` |
| **security-test** | TC-01/02/03 安全扫描（Swagger/Actuator/XSS） | TE 路由 | `security-results/` |
| **test-failure-analysis** | 缺陷 SOP 路由 + RCA + Jira Defect | `execution/` | `defects/` |
| **test-report** | 8 阶段生命周期 + Sprint 报告 + Confluence 发布 | 全流程产物 | `reports/` |
| **testing-orchestrator** | 一键全链路 + 部分执行 + 断点恢复 | 用户输入 | `artifacts/<run-id>/` |

## 使用指南

### testing-orchestrator — 编排器

一键串联所有 Agent。支持全链路和部分执行两种模式。

**参数**：

| 参数 | 说明 |
|------|------|
| 目标环境 | `dev`(默认) / `staging` / `prod` |
| 起始 Agent | 从哪个 Agent 开始（如从测试执行开始） |
| 终止 Agent | 到哪个 Agent 停止（如到用例设计为止） |
| 跳过自动化 | 跳过自动化脚本生成步骤 |
| 恢复运行 | 从指定 Run ID 恢复中断的管道 |
| Jira 同步 | 启用/禁用 Jira X-ray 同步 |
| Confluence 发布 | 启用/禁用 Confluence 报告发布 |
| Loop 模式 | 启用/禁用回路执行（`loopEnabled`） |
| Loop 预算 | 最大回路次数（`loopBudget`） |
| Loop 停止规则 | 可配置停止条件（`loopStopRules`） |

**使用示例**：

```
# 全链路
分析 spec.md 和 PROJ-456，执行全流程测试，环境用 staging

# 只做需求分析和用例设计
分析 docs/requirements.md，生成测试用例，不需要执行

# 恢复断点
恢复 20260604-143000 的运行，从失败点继续

# 跳过自动化生成
分析 PROJ-789，跳过自动化脚本生成，在 localhost:8080 手动执行测试

# 启用 Loop Engineering（最多 3 轮）
分析 PROJ-456，启用 loop 模式，loop 预算 3 轮，失败后自动复测直到收敛
```

**Loop 运行态落盘脚本**（供 orchestrator 调用）：

```bash
python3 .github/scripts/loop/update_loop_state.py artifacts/<run-id>/ --loop-enabled --budget 3 --advance-iteration
```

该脚本会写入：
- `artifacts/<run-id>/loop/_state.json`
- `artifacts/<run-id>/_run.json` 的 `loop` 字段和 `nextAction`

**统一回路运行命令**（单命令串联 TE/FA/Loop 决策）：

```bash
python3 .github/scripts/loop/run_orchestrator_loop.py artifacts/<run-id>/ \
  --loop-enabled --loop-budget 3 --max-cycles 3 \
  --te-command "python3 run_te.py --run-root {run_root}" \
  --fa-command "python3 run_fa.py --run-root {run_root}"
```

说明：
- `--te-command` 与 `--fa-command` 支持模板变量：`{run_root}`、`{iteration}`、`{stage}`。
- 若仅验证 loop 决策链，可加 `--dry-run` 跳过 TE/FA 命令执行。
- 每轮决策历史写入 `artifacts/<run-id>/loop/_history.json`。

**Graph Engineering（MVP）**：

1) 从现有产物构图（节点+边）

```bash
python3 .github/scripts/graph/build_graph_model.py artifacts/<run-id>/
```

输出文件：
- `artifacts/<run-id>/graph/_graph.json`

2) 查询 Defect 影响面（影响 Feature/TCID 与回归集）

```bash
python3 .github/scripts/graph/graph_query.py artifacts/<run-id>/graph/_graph.json defect-impact --defect-id PROJ-123
```

3) 查询 Feature 收敛状态（当前失败集 + 最近 N 次 loop 趋势）

```bash
python3 .github/scripts/graph/graph_query.py artifacts/<run-id>/graph/_graph.json feature-convergence --feature-id FEAT-001 --last-n 5
```

4) 查询高风险热点（基于失败邻域节点连接度排序）

```bash
python3 .github/scripts/graph/graph_query.py artifacts/<run-id>/graph/_graph.json high-risk --top-k 10
```

5) 校验图质量（节点/边合法性、引用完整性、孤立节点）

```bash
python3 .github/scripts/graph/validate_graph.py artifacts/<run-id>/ --rebuild
```

6) 导出 Mermaid 关系图（用于评审可视化）

```bash
python3 .github/scripts/graph/export_graph_mermaid.py artifacts/<run-id>/graph/_graph.json --direction LR
```

输出文件：
- `artifacts/<run-id>/graph/_graph.mmd`

---

### requirement-analysis — 需求分析

从多种来源提取和结构化需求信息，输出功能点、验收标准、业务规则、角色权限、数据实体和需求追溯矩阵。

**支持的输入源**：

| 输入 | 格式 |
|------|------|
| 本地 spec.md | Markdown 文件路径 |
| Jira Issue | Key (`PROJ-123`) 或 URL |
| Confluence Page | 页面 URL |
| 需求文档 | PDF / HTML / Markdown 文件路径 |
| GitHub 仓库（默认） | `{ repo, ref, paths }` 配置 |
| Web 应用页面 | 浏览器自动化抓取 |

**使用示例**：

```
# 分析本地 spec.md
分析 docs/spec.md 的需求，输出结构化需求报告

# 分析 Jira User Story
分析 PROJ-456 的 User Story，提取验收标准和业务规则

# 多源混合分析
读取 spec.md、PROJ-123 和 https://confluence.../PRD，综合分析并生成需求报告

# 含 GitHub 代码上下文
分析 PROJ-456，同时读取 GitHub 仓库 your-org/repo 中 docs/ 目录的需求文档

# HTML 需求文档
分析 docs/requirements.html 中的需求，提取功能点和业务规则
```

---

### test-case-design — 测试用例设计

基于等价类划分和边界值分析理论，覆盖 ISO/IEC 25010 质量特性，生成 CSV 测试资产、脑图文件，可选同步到 Jira Xray。

**输出格式**：

| 格式 | 说明 |
|------|------|
| CSV | UTF-8 BOM + CRLF，Excel 兼容 |
| Markdown 脑图 | 可转 XMind 的结构化大纲 |
| Excel | 通过 `to_excel.py` 导出 |
| XMind | 通过 `xmind_generator.py` 导出 `.xmind` |

**使用示例**：

```
# 基于需求分析结果生成用例
基于 requirements/_summary.md 设计全量测试用例

# 指定代码路径增强用例精确性
基于 requirements/ 设计测试用例，代码路径：src/views/<module>/ 和 src/api/

# 只生成 P0/P1 用例
对 requirements/_feature_list.json 中的 P0/P1 功能点生成测试用例，并同步到 Jira Xray

# 导出 Excel + XMind
生成测试用例后导出 Excel 和 XMind 格式

# 校验当前 CSV-first 用例契约
对 test-cases/ 目录执行 validate.py 校验

# 校验 Markdown 目录资产（可选输入模式）
对 markdown-testcases/ 目录执行 validate.py 校验
```

---

### test-automation-gen — 自动化测试生成

将测试用例转换为 Playwright（UI + API）、Jest（API）和 Pact（契约）自动化脚本。

**使用示例**：

```
# 生成 Playwright UI 测试
生成 test-cases/testcases.csv 中所有用例的 Playwright 自动化脚本

# 生成 API 测试（Playwright API，推荐）
基于 test-cases/testcases.csv 生成 Playwright API 测试脚本，支持 UI+API 联动

# 生成契约测试
基于 test-cases/testcases.csv 生成 Pact 消费者端契约测试

# 构建 Page Object
基于 src/views/<module>/ 为指定模块构建 Page Object Model
```

---

### test-execution — 测试执行

支持人工引导和自动化执行，按 `test_classification` 三路路由，支持双模式 + Discovery States 10 状态枚举 + Per-Batch 输入门禁 + 安全推断规则 + Evidence 匹配校验。

**执行模式**：

| 模式 | 说明 |
|------|------|
| Creation | 自主创建 Test Execution（管道默认） |
| Adoption | 复用已有 Jira/Xray Test Plan + Test Execution |

**结果同步路径**：

| 路径 | 说明 |
|------|------|
| 路径 A | 从 Test Plan 新建 Execution 并关联 |
| 路径 B | 同步到已有 Test Execution |

**使用示例**：

```
# 默认执行（Creation Mode）
在 localhost:8080 上执行 test-cases/_index.csv 中的所有用例

# 只执行 P0
在 TEST-BOARD 板子上执行 P0 回归测试

# 失败重测
只重新执行上一轮 Failed 的用例

# Adoption Mode（复用已有资产）
基于 Test Plan PROJ-PLAN-42 执行测试，adopt 已有 execution

# 数据交叉校验
执行 test-cases/testcases.csv 中所有用例，连接 dev 数据库做交叉校验

# 同步到 Jira Xray
执行后同步结果到 Jira Xray Test Execution
```

---

### performance-test — 性能测试

基于 JMeter 的 API 性能测试管道：预检 → 工作区初始化 → 多并发执行 → 报告 → 历史对比。

**测试模式**：`baseline` | `peak` | `stress` | `soak`

**使用示例**：

```
# Baseline 性能测试
对 API 网关执行 baseline 性能测试，并发 50

# Stress 模式多轮测试
运行 perf-reporting：stress 模式，并发 50→100→200，3 轮

# 指定测试输入
基于 inputs/api-interface.csv 执行性能测试，目标环境 staging

# 重建历史报告
重建上次性能测试报告，更新模板后重新生成

# 对比历史
对 /api/order 接口做 peak 模式测试，对比上次历史数据
```

---

### security-test — 安全测试

轻量级 phase1 安全验证，覆盖 TC-01（Swagger 暴露）、TC-02（Actuator 暴露）、TC-03（反射型 XSS）。

| Verdict | 含义 |
|---------|------|
| `confirmed` | 端点暴露已确认（TC-01/02） |
| `candidate` | XSS 候选，需人工验证（TC-03） |
| `control-observed` | 防御信号已观察 |

**使用示例**：

```
# 快速安全扫描
对 https://dev.example.com 执行 quick-win 安全扫描，approval-id=SEC-2026-001

# 含 XSS 检查
安全测试：目标 dev-api.example.com，包含 XSS 检查，safe-validation 模式

# 浏览器辅助模式
用浏览器辅助模式执行安全扫描，目标不可通过 HTTP 直接访问

# 仅 Swagger/Actuator
对已批准的内部测试环境执行 Swagger/Actuator 暴露检查
```

---

### test-failure-analysis — 失败分析

分析测试失败，进行根因分析（RCA），合并同类根因失败，创建结构化缺陷记录并在 Jira 创建 Defect Issue。

**SOP 路由**：

| 意图 | SOP |
|------|-----|
| 归类/合并/去重/Reopen/批量建单 | defect-uploading |
| 根因分析/字段补齐/Assignee 推荐 | defect-maintenance |

**使用示例**：

```
# 分析所有失败
分析 execution/_summary_stats.json 中的所有失败用例

# 创建 Jira Defect
分析 execution/<module>_execution_result.csv 中的失败，创建 Jira Defect

# 只分析功能缺陷
只分析 Functional Defect 类型的失败，跳过 Test Script Issue

# RCA + 修复方案
对本次所有失败做 RCA 分析，生成修复方案和回归范围
```

---

### test-report — 报告总结

基于 test-report-generator 的 8 阶段生命周期，支持 user-template 和 built-in-template 双模式，生成 Sprint 测试报告并发布到 Confluence。

**报告模式**：

| 模式 | 模板来源 |
|------|---------|
| user-template | 用户提供的 Confluence 页面 |
| built-in-template | 内置 `Template.html`（Chart.js 可视化） |

**使用示例**：

```
# 内置模板 + Sprint 报告
生成 Sprint 148110 的 built-in-template 测试报告，先预览

# 用户模板
使用 user-template 模式，模板来自 Confluence 页面 123456，生成 Sprint 42 的报告

# 正式发布
生成测试报告，预览确认后正式发布到 Confluence QA Space

# 多格式输出
汇总 artifacts/20260604-143000/ 的所有产物，生成 Markdown + Confluence 报告

# 趋势对比
对比上一次运行，生成 Sprint 测试报告，标注 Pass Rate 趋势变化

# 仅生成 HTML（不发布）
生成 built-in-template 的 Sprint 148110 报告，仅输出 HTML，不写 Confluence
```

---

## 端到端场景

### 场景 1：新功能全流程测试

```
"PROJ-456 是新功能 '用户权限管理'，帮我从需求分析到测试报告完整走一遍。环境用 staging，同步到 Jira Xray。"
```

执行路径：`RA → TCD → TAG → TE → FA → TR`

### 场景 2：已有用例的回归测试

```
"test-cases/permission/ 下已有测试用例，在 localhost:8080 执行 P0+P1 回归，失败就创建 Jira Defect。"
```

执行路径：`TE → FA → TR`（从测试执行开始）

### 场景 3：只做需求分析和用例设计

```
"分析 docs/spec-v2.md，生成测试用例和 XMind 脑图，不需要执行。"
```

执行路径：`RA → TCD`（到用例设计为止）

### 场景 4：失败重测

```
"上一轮有 3 个用例失败，只重新执行 Failed 的用例，然后更新测试报告。"
```

执行路径：`TE（retryFailed） → FA → TR`

### 场景 5：Sprint 测试报告

```
"生成 Sprint 150 的测试报告，built-in-template 模式，预览确认后发布到 QA Space。"
```

执行路径：`TR`（Single-Stage）

### 场景 6：安全 + 性能专项

```
"对 dev-api 执行 quick-win 安全扫描，同时对 /api/order 做 stress 性能测试，并发 100。"
```

执行路径：`security-test` + `performance-test`（并行 Single-Stage）

---

## 目录结构

```
.github/
  agents/           (9)  Agent 定义文件
  skills/           (16) Skill 定义文件
  scripts/          (6)  Python 工具脚本
  templates/        (1)  报告模板
  tools/confcli/        本地 Confluence CLI
  config/               Xray/DB/环境 配置文件
  copilot-instructions.md   仓库级入口路由

artifacts/               运行产物（自动创建）
  <run-id>/
    config/              运行配置
    requirements/        RA 输出
    test-cases/          TCD 输出
    automation/          TAG 输出
    execution/           TE 输出
    defects/             FA 输出
    reports/             TR 输出
```

## Stage Model

| Stage | Next Action |
|-------|-------------|
| `requirement-intake` | `generate-testcases` |
| `testcase-generated` | `confirm-testcase` |
| `testcase-reviewed` | `confirm-publish` |
| `assets-ready` | `run-execution-preflight` |
| `execution-ready` | `confirm-execution` |
| `execution-finished` | `confirm-writeback` |
| `result-synced` | `generate-test-report` / `review-defect-bridge` |
| `completed` | `none` |

## 确认关口

| Gate | 时机 | 控制范围 |
|------|------|---------|
| `confirm-testcase` | TCD 生成后 | 用例质量和覆盖 |
| `confirm-publish` | Jira/Xray 资产创建前 | Test/Plan/Execution 创建 |
| `confirm-execution` | Preflight 通过后 | 实际执行开始 |
| `confirm-writeback` | 执行完成后 | 结果写回 Jira/Xray |

## 依赖

| 工具 | 用途 | 安装 |
|------|------|------|
| jira-cli | Jira CLI 操作 | macOS: `brew install ankitpokhrel/jira-cli/jira-cli`<br>Windows: `winget install ankitpokhrel.jira-cli` |
| confcli | Confluence CLI | 本地 `.github/tools/confcli/`，执行 `bash .github/tools/confcli/setup.sh` 安装（运行时环境 `.venv` 为本地重建产物） |
| JMeter | 性能测试 | `brew install jmeter` |
| Playwright | UI 测试 | `npm init playwright@latest` |
| Python 3.x | 脚本执行 | 系统自带 |

## 独立 Skill（无需 Agent 包装）

以下 Skill 不绑定到任何 Agent，可直接在对话中触发：

### db-access — 数据库访问统一技能

**用途**：统一处理数据库 setup + access：初始化配置、校验依赖、查询、结构查看与受控写操作。

```
用 db-access（mode=setup）初始化数据库访问配置
用 db-access（mode=setup）检查数据库访问前置环境
用 db-access（mode=setup）在 connections.yaml 中添加 staging 环境
```

执行流程：`mode=setup`（初始化）或 `mode=query/schema/write`（访问），统一读取 `.github/config/db-access/connections.yaml`。

### prd-to-dev-autotest — 一键自动化测试闭环

**用途**：从 PRD 知识文档到测试执行的一条龙快捷入口，适合不需要全流程编排的快速验证场景。

```
# 从知识目录自动识别代码并执行全量测试
用 prd-to-dev-autotest，知识目录是 prd/<功能名称>/，自动找前后端代码并执行全部用例

# 已有测试用例时直接执行
已有 testcase/<功能名称>.csv，用 prd-to-dev-autotest 跳过生成阶段，在 localhost 执行全部用例

# 指定知识文件
用 prd-to-dev-autotest，知识文件是 docs/requirements.md，在 localhost:8080 上全量回归
```

默认串联：自动识别代码 → `feature-testcase-from-codepoint` 生成用例 → 连接默认项目 `dev` 只读数据库（由连接配置控制）→ 在 `localhost:8080` 执行 → 输出报告和缺陷记录。

> **与 testing-orchestrator 的区别**：`prd-to-dev-autotest` 是固定本地环境的快捷工具，`testing-orchestrator` 是全环境、多 Agent 的编排管道。简单场景用前者，复杂场景用后者。
