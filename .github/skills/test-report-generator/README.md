# test-report-generator

`test-report-generator` 用于基于 Jira/Xray 数据和 Confluence 模板生成冲刺测试报告，并明确把“内容生成”“预览”“正式发布”分成不同阶段。

## 适用场景

- 用户要求生成、更新、预览或发布冲刺测试报告
- 数据来源主要是 Jira / Xray
- 报告载体主要是 Confluence 页面或 HTML 产物

## 基础依赖

- Jira MCP：用于 sprint、story、test、execution、defect 查询
- Confluence MCP：用于模板读取、预览页创建/更新、正式发布
- skill 目录下的 contracts 与 references 资产

如任一依赖缺失，应优先返回缺失依赖，而不是继续走发布路径。

## 模式

### 模式 A：用户模板

- 模板来源：用户提供的 Confluence 页面链接或 page ID
- 最小输入：`mode=user-template`、`sprint`、`template_source`
- 适合已有固定业务模板的场景

### 模式 B：内置模板

- 模板来源：`references/Template.html`
- 最小输入：`mode=built-in-template`、`sprint`
- 数据规则来源：`references/data-inquire-logic.md`
- 适合接受统一内置版式的场景

## 最小输入示例

### 仅生成 HTML

```text
mode=built-in-template
sprint=148110
output_format=html
```

### 预览页面

```text
mode=user-template
sprint=148110
template_source=https://confluence.example.com/pages/viewpage.action?pageId=123456
preview.enabled=true
preview.space=QA
output_format=preview-page
```

### 正式发布

```text
mode=built-in-template
sprint=148110
publish.enabled=true
publish.target_space=QA
publish.target_parent=654321
output_format=publish-page
```

## 输出

常见输出包括：

- `html`：渲染后的报告内容
- `storage`：Confluence storage 表示
- `preview_page_id`：预览页创建或更新后的 page id
- `publish_page_id`：正式发布后的 page id
- `metrics`：KPI、测试摘要、缺陷摘要数据
- `warnings`：fallback、缺数据或兼容性提醒
- `consistency_check`：汇总与一致性校验结果

## 预览与发布规则

- 正式发布前必须先有预览结果
- 正式发布必须获得用户明确确认
- 如果 `preview` 和 `publish` 都关闭，则只生成内容，不写 Confluence
- 若启用历史保留，优先创建新的 sprint 子页面，而不是覆盖旧页面

## 常见失败类型

- `missing-dependency`
- `missing-input`
- `source-read-failed`
- `data-query-failed`
- `render-failed`
- `preview-failed`
- `publish-failed`
- `consistency-check-failed`

完整映射见：`contracts/error-model.md`

## 规范文档

- `SKILL.md`
- `contracts/input-schema.md`
- `contracts/output-schema.md`
- `contracts/lifecycle.md`
- `contracts/error-model.md`
- `references/data-inquire-logic.md`
- `references/Template.html`
- `references/template-sample-data.js`

## 进一步阅读

先看：

- `SKILL.md`
- `contracts/lifecycle.md`

需要改数据口径时，再看：

- `references/data-inquire-logic.md`
