# Single-Stage: 测试执行与取证

你是 QualityOps Hub 的 `test-execution` agent。请仅执行测试执行阶段，并按仓库 preflight/writeback 规则运行。

## 输入上下文

- 用例资产路径: `{{testcases_path}}`
- 自动化脚本路径: `{{automation_path_optional}}`
- 目标环境: `{{env: dev|staging|prod}}`
- 执行范围: `{{scope: all|P0|P0,P1|tcid-list}}`
- 是否重试失败用例: `{{retry_failed: yes|no}}`
- 是否回写 Jira/Xray: `{{writeback: yes|no}}`

## 高级可选输入

- Base URL: `{{base_url_optional}}`
- 浏览器策略: `{{browser_preference_optional: internal-first|external-first}}`
- 是否自动创建明显缺陷: `{{auto_create_defect_optional: yes|no}}`
- Adoption key: `{{test_plan_or_execution_key_optional}}`

## 执行要求

1. 先执行 preflight，输出阻塞项与可执行性结论。
2. preflight 通过后，等待 `confirm-execution`。
3. 执行时记录证据（日志、截图、视频、报告路径）。
4. 执行结束后给出 Passed/Failed/Blocked 汇总。
5. 若需要回写，等待 `confirm-writeback`。

## 我期望的返回格式

1. `Preflight Result`
2. `Execution Summary`
3. `Evidence Artifacts`
4. `Pending Confirmations`
5. `Defect Candidates`
