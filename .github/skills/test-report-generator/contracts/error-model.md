# Error Model

## Error Types

| Error Type | Stage | Retry | Fallback | Default Status | Default Next Action |
| --- | --- | --- | --- | --- | --- |
| `missing-dependency` | `Initialize` | After environment fix | No | `blocked` | `need-mode-confirmation` |
| `missing-input` | `Resolve Inputs` | After user input | No | `blocked` | `need-template` or `need-sprint` or `need-publish-target` |
| `source-read-failed` | `Load Source` | Yes | Mode-specific only | `blocked` | `need-template` |
| `data-query-failed` | `Collect Data` | Yes | Limited | `blocked` | `need-sprint` |
| `render-failed` | `Render Report` | Yes | No | `blocked` | `fix-render-inputs` |
| `preview-failed` | `Preview` | Yes | Return HTML only | `partial` | `ready-for-preview` |
| `publish-failed` | `Publish` | Yes | Keep preview result | `partial` | `ready-for-publish` |
| `consistency-check-failed` | `Render Report` | After data fix | No | `blocked` | `fix-consistency-data` |

## Mapping Rules

- `missing-input` must name the missing field explicitly.
- `preview-failed` may still return `artifacts.html`.
- `consistency-check-failed` must populate `consistency_check.failed_rules`.
