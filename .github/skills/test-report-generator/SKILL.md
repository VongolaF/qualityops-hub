---
name: test-report-generator
version: "1.0.0"
description: "Use when generating sprint test reports from Jira/Xray and Confluence data, with preview and publish handled as separate phases."
user-invocable: true
argument-hint: "[/test-report-generator mode=<user-template|built-in-template> sprint=<id|name> template=<confluence link|page id optional> project=<key optional>]"
deps:
  internal: [jira-management, confluence-docs]
  external: []
---

# Test Report Generator

## Goal

Generate sprint test reports using either a user-provided template or a built-in template, with strict separation between content generation, preview, and official publish.

## Trigger Conditions

- User requests to generate, update, preview, or publish Jira/Xray + Confluence sprint test reports
- Repository-level full-chain orchestration enters reporting stage after execution-result sync
- If `mode` is not locked, ask for mode first and do not continue pipeline stages

## Base Dependencies

- Jira data source provided by `jira-management` (sprint/story/test/execution/defect data)
- Confluence read/publish provided by `confluence-docs` (template read + preview/final page create/update)
- If any dependency is missing, return `missing-dependency` per `contracts/error-model.md`

## Modes

- `user-template`: template from user-provided Confluence page
- `built-in-template`: template from `references/Template.html`

Once mode is locked, keep it unchanged until user explicitly switches.

## Specification Documents

- Usage guide: `README.md`
- Input contract: `contracts/input-schema.md`
- Output contract: `contracts/output-schema.md`
- Lifecycle: `contracts/lifecycle.md`
- Error model: `contracts/error-model.md`
- Data rules: `references/data-inquire-logic.md`
- Built-in template: `references/Template.html`
- Template sample data: `references/template-sample-data.js`
- Preference file: `preference.md` (located in this skill directory)

## Execution Rules

1. Follow lifecycle from `contracts/lifecycle.md`
2. Parse inputs by `contracts/input-schema.md`
3. Produce outputs by `contracts/output-schema.md`
4. Handle failures/fallbacks by `contracts/error-model.md`
5. For `built-in-template`, compute metrics strictly by `references/data-inquire-logic.md`
6. When invoked from full-chain post-execution stage, treat synced Jira/Xray execution + defect data as canonical report source; do not re-decide defect strategy here
7. Preview must exist before final publish, and user must explicitly confirm publish
8. Preferences may only store reusable defaults, never sprint one-off data

## Response Conventions

- Keep responses concise
- If required input is missing, ask only for the single required item for current stage
- In summaries, prioritize `status`, `artifacts`, `warnings`, `next_action`

## Out of Scope

- Defect governance strategies beyond test reporting
- Confluence information architecture changes outside test-reporting scope
