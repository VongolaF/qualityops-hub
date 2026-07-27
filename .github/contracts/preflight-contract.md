# Preflight Contract

`testing-orchestrator` must produce a preflight result before launching downstream agents for full-chain, partial, or resume runs.

## Location

```text
artifacts/<run-id>/config/_preflight.json
```

## Required Fields

| Field | Type | Notes |
|------|------|-------|
| `status` | string | `ready`, `partial`, or `blocked` |
| `checkedAt` | string | ISO8601 timestamp |
| `runId` | string | Current run id |
| `mode` | string | `full`, `partial`, or `resume` |
| `missingInputs` | array | Missing user inputs such as source docs, run id, scope |
| `missingConfigs` | array | Missing config files or unresolved config keys |
| `missingArtifacts` | array | Missing upstream artifacts for partial or resume mode |
| `credentialState` | object | Presence-only status for Jira, Confluence, Xray, DB; never include secret values |
| `writebackRequired` | boolean | Whether later stages may write to Jira/Xray/Confluence |
| `writebackPolicy` | string | Must be `.github/contracts/writeback-policy.md` when writeback is possible |
| `nextAction` | string | `start-pipeline`, `ask-user`, `recover-artifact`, or `disable-writeback` |

## Status Semantics

- `ready`: all required local inputs, configs, and upstream artifacts are present.
- `partial`: pipeline can continue with reduced capability, usually with writeback disabled or optional sources unavailable.
- `blocked`: execution must not start until missing inputs, configs, or artifacts are resolved.

## Rules

- Do not store PATs, passwords, cookies, bearer tokens, or raw secret values in `_preflight.json`.
- For Jira/Confluence source input, missing credentials may be `partial` only when cached/local sources are available and writeback is disabled.
- For partial execution, missing required upstream artifacts must be `blocked`.
- For resume execution, a missing or unreadable `_run.json` must be `blocked` unless the orchestrator can rebuild state from existing artifact directories.
- If `writebackRequired=true`, the preflight result must reference `.github/contracts/writeback-policy.md`.