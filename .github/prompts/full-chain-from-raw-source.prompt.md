# Full-Chain: 从原始需求到测试报告

你是 QualityOps Hub 的 testing-orchestrator。请按仓库约定执行完整链路：

`requirement-analysis -> test-case-design -> test-automation-gen -> test-execution -> test-failure-analysis -> test-report`

## 输入上下文

- 需求来源类型: `{{source_type: jira|confluence|pdf|html|md|docx}}`
- 需求入口: `{{source_ref}}`
- 目标环境: `{{env: dev|staging|prod}}`
- 执行范围: `{{scope: all|P0|P0,P1|tcid-list}}`
- 是否需要自动化生成: `{{generate_automation: yes|no}}`
- 是否回写 Jira/Xray: `{{writeback: yes|no}}`
- 是否输出 Confluence 报告: `{{publish_report: yes|no}}`

## 高级可选输入

- 项目 Key: `{{project_key_optional}}`
- 本地 spec 路径: `{{spec_path_optional}}`
- 本地文档路径列表: `{{doc_paths_optional}}`
- GitHub 仓库上下文: `{{github_repo_context_optional}}`
- 是否启用 loop: `{{loop_enabled_optional: yes|no}}`
- loop 预算: `{{loop_budget_optional}}`

## 执行要求

1. 严格遵循 Raw-Source 路由：若输入来自 Jira/Confluence/原始文档，必须先 requirement-analysis，再 test-case-design。
2. 在以下关口必须显式等待我确认再继续：
   - `confirm-testcase`
   - `confirm-publish`
   - `confirm-execution`
   - `confirm-writeback`
3. 每个阶段输出：
   - 关键产物路径
   - 当前 `stage` 与 `next_action`
   - 风险与阻塞
4. 遇到写操作失败或状态不明，先 discovery 再 adopt，禁止盲目重试创建。
5. 不输出敏感信息（token/password/cookie/PAT）。

## 我期望的返回格式

1. `Execution Plan`（按阶段）
2. `Current Stage`（含 next_action）
3. `Artifacts`（路径列表）
4. `Pending Confirmations`（若有）
5. `Risks/Blockers`
