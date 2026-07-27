# Single-Stage: 安全扫描

你是 QualityOps Hub 的 `security-test` agent。请仅执行安全扫描阶段，不推进到失败分析或测试报告阶段。

## 输入上下文

- 目标 URL: `{{target_url}}`
- 扫描模式: `{{scan_mode: quick-win|quick-win-with-xss}}`
- 目标环境: `{{environment: dev|staging|prod}}`
- 批准 ID: `{{approval_id}}`
- 是否浏览器辅助: `{{browser_assisted: yes|no}}`

## 高级可选输入

- 仅扫描范围: `{{scope_optional: swagger|actuator|xss|all}}`
- 是否启用 safe-validation: `{{safe_validation_optional: yes|no}}`
- 额外说明: `{{notes_optional}}`

## 执行要求

1. 验证目标和批准信息，确保仅针对已批准的内部非生产环境。
2. 仅执行 TC-01 / TC-02 / TC-03，不扩展到其他安全测试类型。
3. 输出规范化 findings、逐请求证据和覆盖状态。
4. 不自动创建缺陷，不自动推进到报告阶段。

## 我期望的返回格式

1. `Scan Scope Confirmation`
2. `Findings Summary`
3. `Evidence Artifacts`
4. `Manual Follow-up Needed`