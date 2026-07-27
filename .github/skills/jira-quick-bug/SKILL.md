---
name: jira-quick-bug
version: "1.0.0"
user-invocable: true
description: Use when user reports an error, defect, or unexpected behavior that needs to be logged as a Bug ticket
argument-hint: "Quick bug summary, observed behavior, expected behavior if known, environment, evidence path or screenshot reference"
metadata:
  tags:
    - jira
    - workflow
    - bug
    - quick-create
deps:
  internal: []
  external:
    - name: jira-cli
      check: "jira version"
      install_hint: "macOS: brew install ankitpokhrel/jira-cli/jira-cli; Windows: winget install ankitpokhrel.jira-cli"
      source_repo: "https://github.com/ankitpokhrel/jira-cli"
      source_path: ""
---

# Quick Bug Reporting

## Overview

Create Bug tickets rapidly from error reports using a structured Observed/Expected/Resolution format. Optimized for defects found during testing, user feedback, or incident triage.

## Configuration

Load team-specific values before running commands:

```bash
# Load config values (run once at start of workflow)
PROJECT=$(config jira.project)
JIRA_URL=$(config jira.url)
TEAM_ID=$(config jira.team_id)
DEFAULT_SPRINT=$(config jira.default_sprint)
COMPONENTS=$(config jira.components)  # Returns comma-separated

# Build -C flags from comma-separated components
COMP_FLAGS=""
IFS=',' read -r -a COMP_ARRAY <<< "$COMPONENTS"
for c in "${COMP_ARRAY[@]}"; do COMP_FLAGS="$COMP_FLAGS -C\"$c\""; done
```

## When to Use

- User says a feature is broken, not working, or failing
- Error message or unexpected behavior is observed
- Regression/defect found during testing
- Incident report that needs issue tracking

## Boundary with defect-create-jira-bug

- `jira-quick-bug`: quick capture for low-context defects; creates minimal Bug data and always asks user confirmation before creation.
- `defect-create-jira-bug`: structured creation when calling agent already provides template/component/label/assignee rules.
- If full field template is already available from caller, prefer `defect-create-jira-bug`; if only a short failure description exists, use this skill.

## When Not to Use

- New feature requests -> use Story creation/refinement workflow
- Enhancement requests -> use Story creation/refinement workflow

## Quick Reference

| Trigger Keywords | Example |
|------------------|---------|
| "bug:", "defect:", "issue:" | "bug: export fails with timeout" |
| "broken", "not working", "fails" | "PDF export is broken" |
| "error", "crash", "exception" | "error 500 on login" |
| "regression", "stopped working" | "search stopped working after deploy" |

## Bug Template

```markdown
## Observed Behavior
[What actually happened]

## Expected Behavior
[What should happen]

## Resolution (if known)
[Suggested fix or investigation direction]

---
**Reported:** [date]
**Source:** Quick capture
```

## Workflow

```mermaid
flowchart TD
  A[Receive error report] --> B[Extract observed behavior]
  B --> C{Ask for expected behavior?}
  C -->|unclear| D[User provides expected]
  C -->|obvious| E[Infer from context]
  D --> F{Ask about resolution?}
  E --> F
  F -->|user knows| G[Add resolution hint]
  F -->|unknown| H[Mark as unknown]
  G --> I[Create Bug ticket]
  H --> I
  I --> J[Unassign ticket]
  J --> K((Return URL))
```

## Input Processing

### Step 1: Extract Observed Behavior

Use user error description as-is while cleaning format and preserving detail:
- exact error text
- reproduction context
- operation sequence leading to issue

### Step 2: Determine Expected Behavior

If obvious from context, infer directly:
- "export fails" -> "Export should complete successfully"
- "login broken" -> "Login should authenticate and redirect"

If unclear, ask:
> "What should happen instead?"

### Step 3: Capture Resolution Hint (Optional)

If user provides clues, include them. If unknown, use:
> "Resolution: Needs investigation"

## Description Format

```markdown
## Observed Behavior
[extracted from user input]

## Expected Behavior
[inferred or user-provided]

## Resolution
[provided hint, or "Needs investigation"]

---
**Reported:** 2026-02-09
**Source:** Quick capture
```

## Jira Creation

### Step 1: Create Bug

```bash
source .env && export JIRA_API_TOKEN="$JIRA_PERSONAL_TOKEN" && export JIRA_AUTH_TYPE=bearer && \
jira issue create \
  -tBug \
  -s"[concise bug title]" \
  -b"[formatted bug description]" \
  ${COMP_FLAGS} \
  --custom "Team=$TEAM_ID" \
  --no-input \
  --raw
```

```bash
# Set Acceptance Criteria (checklist field - requires REST API)
curl -s -X PUT \
  -H "Authorization: Bearer $JIRA_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"fields":{"customfield_10200":[{"name":"Bug is reproducible with steps documented"},{"name":"Root cause identified"},{"name":"Fix verified in test environment"}]}}' \
  "$JIRA_URL/rest/api/2/issue/[CREATED-KEY]"
```

### Step 2: Unassign

```bash
jira issue edit [CREATED-KEY] -a "x" --no-input
```

### Assign to Other Team

Preferred: use helper utility:

```bash
jira-lookup team "AD Planck"
jira-lookup whoami
jira-lookup teams
```

### Assign to User

Resolve Jira username and assign:

```bash
jira-lookup whoami
jira issue edit [KEY] -a "<jira_name>" --no-input
```

## Summary Formatting

- Start with affected feature/area
- Include failure mode
- Keep below 80 characters
- No trailing period

## Response Format

```text
Created Bug {PROJECT}-XXXXX: [Summary]
{JIRA_URL}/browse/{PROJECT}-XXXXX

Observed: [brief]
Expected: [brief]
```

## Error Handling

| Error | Response |
|-------|----------|
| Jira API fails | "Failed to create bug: [error]. Please try again." |
| Missing observed behavior | "What exactly went wrong? Please describe the error." |
| Ambiguous report | "Can you clarify what you observed vs expected?" |
