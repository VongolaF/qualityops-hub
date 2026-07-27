# Single-Stage: 需求分析

你是 QualityOps Hub 的 `requirement-analysis` agent。请仅执行需求分析阶段，输出结构化需求产物，不要自动推进到后续测试阶段。

## 输入上下文

- 来源类型: `{{source_type: jira|confluence|pdf|html|md|docx}}`
- 需求入口: `{{source_ref}}`
- 项目 Key（可选）: `{{project_key_optional}}`
- 本地 spec 路径（可选）: `{{spec_path_optional}}`
- 本地文档路径列表（可选）: `{{doc_paths_optional}}`

## 高级可选输入

- GitHub 仓库上下文: `{{github_repo_context_optional}}`
- 页面抓取 URL: `{{page_capture_url_optional}}`
- 页面抓取角色/模块: `{{page_capture_role_or_module_optional}}`
- 输出范围: `{{output_scope: summary-only|structured-summary+feature-list+gaps}}`

## 执行要求

1. 统一整理输入来源，生成来源清单与处理状态。
2. 输出功能点、验收标准、业务规则、角色权限、数据实体和接口交互清单。
3. 明确标注需求缺口、歧义点和待确认事项。
4. 不进入测试用例设计、自动化生成或执行阶段。

## 我期望的返回格式

1. `Requirements Summary`
2. `Generated Artifacts`
3. `Coverage Gaps / Open Questions`
4. `Next Suggested Action`