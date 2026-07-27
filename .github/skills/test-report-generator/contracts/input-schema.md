# Input Schema

## Canonical Fields

```text
mode: user-template | built-in-template
sprint:
  id?: string
  name?: string
project_key?: string
template_source?: string
preview:
  enabled: boolean
  space?: string
  parent?: string
  page_id?: string
publish:
  enabled: boolean
  target_space?: string
  target_parent?: string
  allow_root?: boolean
preferences?:
  language?: string
  report_type?: string
  preserve_history?: boolean
  preview_location?: string
story_scope?: string
output_format: html | confluence-storage | preview-page | publish-page
```

## Rules

1. `mode` must be resolved before any later phase.
2. `sprint` is always required.
3. `template_source` is required only in `user-template` mode.
4. `preview.enabled=false` and `publish.enabled=false` means content generation only.
5. Explicit user input overrides `preference.md`.

## Resolution Priority

1. Explicit user instruction
2. `preference.md`
3. Mode-specific canonical source
4. Skill defaults
