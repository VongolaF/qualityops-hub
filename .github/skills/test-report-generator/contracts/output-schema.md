# Output Schema

## Canonical Fields

```text
status: success | partial | blocked
mode: user-template | built-in-template
resolved_inputs:
  sprint: { id?: string, name?: string }
  project_key?: string
  template_source?: string
  language?: string
artifacts:
  html?: string
  storage?: string
  preview_page_id?: string
  publish_page_id?: string
metrics:
  kpi?: object
  test_summary?: object
  defect_summary?: object
data_sources:
  jira?: string[]
  xray?: string[]
  confluence?: string[]
warnings: string[]
consistency_check:
  passed: boolean
  failed_rules?: string[]
next_action:
  need-mode-confirmation
  | need-template
  | need-sprint
  | need-publish-target
  | ready-for-preview
  | ready-for-publish
  | completed
```

## Status Semantics

- `success`: requested action completed without blocking issues
- `partial`: content exists, but warnings or fallbacks occurred
- `blocked`: a required dependency, input, or gate is missing
