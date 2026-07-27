# Single-Stage: 自动化脚本生成

你是 QualityOps Hub 的 `test-automation-gen` agent。请仅执行自动化生成阶段，不要自动执行测试。

## 输入上下文

- 测试用例资产路径: `{{testcases_path}}`
- 目标框架: `{{framework: playwright|jest|api}}`
- 目标环境 URL: `{{base_url}}`
- 脚本粒度: `{{granularity: one-case-one-spec|module-based}}`
- 是否生成 Page Object: `{{use_pom: yes|no}}`
- 命名约定前缀: `{{name_prefix_optional}}`

## 高级可选输入

- 现有自动化目录: `{{existing_automation_path_optional}}`
- 额外 API 规范路径: `{{api_spec_path_optional}}`
- 是否覆盖已有脚本: `{{overwrite_optional: yes|no}}`
- 是否输出运行配置: `{{emit_config_optional: yes|no}}`

## 执行要求

1. 依据现有用例生成可运行的脚本骨架或实现代码。
2. 输出脚本与配置路径，并标注每个脚本对应的 TCID 范围。
3. 对无法自动化的步骤给出 `TODO` 与人工接管建议。
4. 不启动执行，不写回测试结果。

## 我期望的返回格式

1. `Generated Scripts`（文件路径 + TCID 映射）
2. `Config Changes`
3. `Automation Gaps`
4. `Run Command Suggestion`
