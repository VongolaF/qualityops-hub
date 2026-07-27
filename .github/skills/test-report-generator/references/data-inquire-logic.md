# Test Report 数据获取逻辑（Canonical）

> 本文件是 test-report-generator 的唯一数据口径真源。
> `SKILL.md`、`README.md` 与 `contracts/` 只允许引用本文件，不得复制或改写统计规则正文。

## 一、需求和验证（图表数据）
### 1) 各 Story 缺陷占比
- 先获取指定 Sprint 下的 Story 列表。
- 再基于这些 Story 获取其关联 Defect。
- 按 Story 聚合 Defect 数量，写入“各 Story 缺陷占比”图。

### 2) 各 Story Test 类型（Manual / Auto）
- 先获取指定 Sprint 下的 Story 列表。
- 再基于这些 Story 获取其关联 Test。
- 读取每个 Test 的类型字段（Manual / 非 Manual）。
- 统计规则：
  - `Manual`：类型为 Manual。
  - `Auto`：非 Manual 一律计入 Auto。
- 按 Story 聚合 Manual/Auto 数量，写入“各 Story Test 类型”图。

## 二、Summary of Test Results（表格数据）
- 先获取指定 Sprint 下的 Story 列表。
- 再获取这些 Story 下的全部 Test 状态数据。
- 按 Story 统计各状态数量（如 No Run / Passed / Failed / Blocked / N/A）。
- 将统计结果写入 “Summary of Test Results” 表格（含汇总行）。

## 三、Defect Lifecycle Analysis（饼图数据）
- 先获取指定 Sprint 下的 Story 列表。
- 再获取这些 Story 下的 Defect。
- 对 Defect 按以下字段分别聚合并写入饼图：
  - `Status`
  - `Severity`
  - `Defect Introduction Stage`
  - `Causes Of Defects`

## 四、数据口径要求
- Defect 分析必须基于真实 Jira Defect 数据，不可用 Story 替代 Defect。
- 统计范围以“指定 Sprint 下 Story 的关联数据”为准。