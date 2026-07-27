# QualityOps Hub Prompt Pack

本目录提供可直接复制到 Copilot Chat 使用的 `prompt.md` 模板。

## 模板清单

- `single-stage-requirement-analysis.prompt.md`
- `full-chain-from-raw-source.prompt.md`
- `single-stage-testcase-design.prompt.md`
- `single-stage-automation-generation.prompt.md`
- `single-stage-test-execution.prompt.md`
- `single-stage-performance-test.prompt.md`
- `single-stage-security-test.prompt.md`
- `failure-analysis-and-defect.prompt.md`
- `sprint-test-report.prompt.md`

## 使用方法

- 打开对应模板。
- 替换 `{{...}}` 占位符。
- 整段粘贴到 Copilot Chat。
- 若涉及 Jira/Xray/Confluence 写操作，按仓库规范走显式确认关口。

## Examples

### Example 1: Single-Stage（仅需求分析）

模板：`single-stage-requirement-analysis.prompt.md`

```text
source_type: jira
source_ref: ORIONTEST-1234
project_key_optional: ORIONTEST
github_repo_context_optional: your-org/product-docs@main:docs/requirements/
output_scope: structured-summary+feature-list+gaps
```

### Example 2: Full-Chain（从 Jira 需求到测试报告）

模板：`full-chain-from-raw-source.prompt.md`

```text
source_type: jira
source_ref: ORIONTEST-1234
env: staging
scope: P0,P1
generate_automation: yes
writeback: yes
publish_report: no
```

### Example 3: Single-Stage（仅生成测试用例）

模板：`single-stage-testcase-design.prompt.md`

```text
requirements_path: requirements/ORIONTEST-1234/
code_path_optional: services/auth-service/
output_format: csv+md
priority_rule: risk-based
prepare_publish: no
```

### Example 4: Single-Stage（仅执行测试并取证）

模板：`single-stage-test-execution.prompt.md`

```text
testcases_path: test-cases/system/auth/
automation_path_optional: automation/playwright/system/auth/
env: dev
scope: tcid-list
retry_failed: yes
writeback: no
```

### Example 5: Single-Stage（性能测试）

模板：`single-stage-performance-test.prompt.md`

```text
api_input: performance-testing/inputs/api-interface-template.csv
test_mode: peak
concurrency: 20,50,100
rounds: 2
env: staging
```

### Example 6: Single-Stage（安全扫描）

模板：`single-stage-security-test.prompt.md`

```text
target_url: https://staging.example.internal/app
scan_mode: quick-win-with-xss
environment: staging
approval_id: APPSEC-1234
browser_assisted: no
```

### Example 7: Single-Stage（失败分析并产出缺陷草案）

模板：`failure-analysis-and-defect.prompt.md`

```text
execution_path: execution/2026-07-22-run-01/
create_jira_defect: yes
need_fix_suggestion: yes
merge_rule: by-business-step
```

### Example 8: Single-Stage（冲刺测试报告）

模板：`sprint-test-report.prompt.md`

```text
mode: built-in-template
sprint_id_or_name: Sprint 150
project_key_optional: ORIONTEST
preview_first: yes
publish: no
```
