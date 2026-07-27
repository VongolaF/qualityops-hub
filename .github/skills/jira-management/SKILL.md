---
name: jira-management
version: "1.0.0"
user-invocable: true
description: Use when working with Jira backlogs, sprints, issues, or needing to execute JQL queries and manage issue workflows
argument-hint: "[JQL query|issue key|operation create|edit|comment|link] [project/sprint/team optional]"
metadata:
  tags:
    - jira
    - workflow
    - backlog
deps:
  internal: []
  external:
    - name: jira-cli
      check: "jira version"
      install_hint: "macOS: brew install ankitpokhrel/jira-cli/jira-cli; Windows: winget install ankitpokhrel.jira-cli"
      source_repo: "https://github.com/ankitpokhrel/jira-cli"
      source_path: ""
---

# Jira Management (via jira-cli)

## Overview

Use `jira-cli` (ankitpokhrel/jira-cli) for comprehensive Jira operations. All Jira actions are executed through Bash commands; MCP tools are not required.

## Configuration

Load team-specific values before running any commands. These variables are used throughout all examples below:

```bash
# Load config values (run once at start of workflow)
PROJECT=$(config jira.project)
JIRA_URL=$(config jira.url)
BOARD_ID=$(config jira.board_id)
TEAM_ID=$(config jira.team_id)
DEFAULT_SPRINT=$(config jira.default_sprint)
COMPONENTS=$(config jira.components)  # Comma-separated

# Build -C flags from comma-separated components
COMP_FLAGS=""
IFS=',' read -r -a COMP_ARRAY <<< "$COMPONENTS"
for c in "${COMP_ARRAY[@]}"; do COMP_FLAGS="$COMP_FLAGS -C\"$c\""; done
```

## When to Use

- Creating or updating Jira issues
- Executing JQL queries for reporting
- Managing sprint planning and tracking
- Backlog grooming and prioritization
- Viewing issue details, comments, or raw JSON
- Adding comments to issues
- Linking issues or adding remote links

## When Not to Use

- **Confluence operations** — use `confcli` CLI tool instead (see `confluence-docs` skill)
- **Quick bug creation from brief input** — use `jira-quick-bug`; quick story creation depends on separately installed story workflow capabilities

## Prerequisites

If this is the first time using `jira-cli`, or if `~/.config/.jira/.config.yml` does not exist, initialize the CLI config first:

```bash
source .env && \
export JIRA_API_TOKEN="$JIRA_PERSONAL_TOKEN" && \
export JIRA_AUTH_TYPE=bearer && \
jira init
```

Every `jira` command MUST be preceded by env setup. Use this pattern for ALL Bash calls:

```bash
source .env && \
export JIRA_API_TOKEN="$JIRA_PERSONAL_TOKEN" && \
export JIRA_AUTH_TYPE=bearer && \
jira <command>
```

**Config location:** `~/.config/.jira/.config.yml`
**Default project:** `$PROJECT` (from `jira.project`)
**Board:** `$BOARD_ID` (from `jira.board_id`)

## Key Flags

| Flag | Purpose | When to Use |
|------|---------|-------------|
| `--plain` | Tab-separated table output | Default for all list/view commands |
| `--raw` | Full JSON response from Jira API | When you need custom fields, full metadata |
| `--no-input` | Disable interactive prompts | ALWAYS use for create/edit/comment in automation |
| `--no-headers` | Skip table header row | Parsing output programmatically |
| `--columns` | Select specific columns | `--columns KEY,SUMMARY,STATUS,ASSIGNEE` |
| `--debug` | Show HTTP request details | Troubleshooting only |

**IMPORTANT:** Always use `--plain` or `--raw` for readable output. Never rely on interactive/TUI mode.

## Quick Reference

| Task | CLI Command |
|------|-------------|
| Search issues | `jira issue list --plain -q "JQL_QUERY"` |
| View issue | `jira issue view ISSUE-KEY --plain` |
| View raw JSON | `jira issue view ISSUE-KEY --raw` |
| Create issue | `jira issue create -tStory -s"Summary" -b"Description" --no-input` |
| Update issue | `jira issue edit ISSUE-KEY -s"New summary" --no-input` |
| Add comment | `jira issue comment add ISSUE-KEY "Comment body"` |
| List sprints | `jira sprint list --table --plain --state active` |
| Link issues | `jira issue link ISSUE-1 ISSUE-2 "Blocks"` |
| Remote link | `jira issue link remote ISSUE-KEY URL "Title"` |
| My username | `jira me` |
| Server info | `jira serverinfo` |

## Search (JQL)

```bash
# Basic search with columns
jira issue list --plain -q "project = $PROJECT AND status = 'In Progress'" \
  --columns KEY,SUMMARY,STATUS,ASSIGNEE

# Paginate results (start:limit, max 100)
jira issue list --plain -q "project = $PROJECT AND component = 'WS05.RPR.VAL'" \
  --paginate 0:20

# Filter by assignee
jira issue list --plain -a "q476986" --paginate 10

# Filter by type and status
jira issue list --plain -tBug -s"Open" -s"New"

# Team filter (custom field in JQL)
jira issue list --plain -q "project = $PROJECT AND cf[10115] = $TEAM_ID"

# Sprint filter
jira issue list --plain -q "project = $PROJECT AND sprint in openSprints()"

# Component filter
jira issue list --plain -q "project = $PROJECT AND component = 'WS05.RPR.VAL'"
```

**JQL notes:**
- Do NOT include `ORDER BY` in `-q` queries — jira-cli appends its own (use `--order-by` and `--reverse` flags instead)
- Quote component names with dots: `'WS05.RPR.VAL'`
- Custom fields in JQL use `cf[ID]` syntax: `cf[10115] = 5597`

### Common JQL Patterns

```sql
-- My open issues
project = $PROJECT AND assignee = currentUser() AND resolution = Unresolved

-- Blocked issues
project = $PROJECT AND status = Blocked

-- Recently updated
project = $PROJECT AND updated >= -7d

-- Unestimated stories
project = $PROJECT AND issuetype = Story AND "Story Points" is EMPTY AND status != Done

-- Current sprint
project = $PROJECT AND sprint in openSprints()

-- Epics by DevCycle
project = $PROJECT AND issuetype = Epic AND fixVersion = 'DC25.11'

-- Team-scoped query
project = $PROJECT AND cf[10115] = $TEAM_ID AND sprint in openSprints()
```

## View Issue

```bash
# Human-readable summary
jira issue view ORIONINIT-12345 --plain

# With recent comments
jira issue view ORIONINIT-12345 --plain --comments 5

# Full JSON (for custom fields, components, team, etc.)
jira issue view ORIONINIT-12345 --raw
```

### Extract Custom Fields from Raw JSON

```bash
# Extract specific fields with python
jira issue view ORIONINIT-12345 --raw | python3 -c "
import sys, json
d = json.load(sys.stdin)
f = d['fields']
print(json.dumps({
    'key': d['key'],
    'summary': f['summary'],
    'status': f['status']['name'],
    'assignee': (f.get('assignee') or {}).get('displayName', 'Unassigned'),
    'components': [c['name'] for c in f.get('components', [])],
    'team': f.get('customfield_10115'),
    'story_points': f.get('customfield_10111'),
    'sprint': f.get('customfield_10110'),
    'fix_versions': [v['name'] for v in f.get('fixVersions', [])],
    'labels': f.get('labels', []),
}, indent=2))
"
```

## Create Issue

```bash
# Create a Story
jira issue create \
  -tStory \
  -s"Implement feature X" \
  -b"As a user, I want to..." \
  ${COMP_FLAGS} \
  --custom "Team=$TEAM_ID" \
  --no-input \
  --raw

# Create a Bug
jira issue create \
  -tBug \
  -s"Error when processing signal Y" \
  -b"Observed: crash on null input. Expected: graceful handling." \
  -yHigh \
  ${COMP_FLAGS} \
  --custom "Team=$TEAM_ID" \
  --no-input \
  --raw

# Create with fix version
jira issue create \
  -tStory \
  -s"Summary" \
  -b"Description" \
  --fix-version "DC25.11" \
  --no-input \
  --raw
```

**Board-required fields for board `$BOARD_ID`:**

| Field | Flag / Custom | Value |
|-------|---------------|-------|
| Project | (default from config) | `$PROJECT` |
| Components | `-C` (repeatable) | From `jira.components` |
| Team | `--custom "Team=$TEAM_ID"` | From `jira.team_id` |
| Sprint | `--custom "Sprint=$DEFAULT_SPRINT"` | From `jira.default_sprint` |

**After creation:** Use `--raw` to capture the created issue key from the JSON response.

## Update Issue

```bash
# Update summary
jira issue edit ORIONINIT-12345 -s"Updated title" --no-input

# Update description (from stdin)
echo "New description body" | jira issue edit ORIONINIT-12345 --no-input

# Update assignee
jira issue edit ORIONINIT-12345 -a "username" --no-input

# Unassign (set to empty)
jira issue edit ORIONINIT-12345 -a "x" --no-input

# Add labels (appends)
jira issue edit ORIONINIT-12345 -l "needs-review" --no-input

# Remove a label (prefix with -)
jira issue edit ORIONINIT-12345 --label "-needs-review" --no-input

# Update components (replaces all)
jira issue edit ORIONINIT-12345 ${COMP_FLAGS} --no-input

# Update custom fields
jira issue edit ORIONINIT-12345 --custom "Team=$TEAM_ID" --no-input

# Add fix version
jira issue edit ORIONINIT-12345 --fix-version "DC25.11" --no-input
```

## Comments

```bash
# Add comment
jira issue comment add ORIONINIT-12345 "This is my comment"

# Multi-line comment
jira issue comment add ORIONINIT-12345 $'Line one\n\nLine two with **markdown**'

# Comment from stdin (pipe)
echo "Comment from pipeline" | jira issue comment add ORIONINIT-12345

# Comment from file
jira issue comment add ORIONINIT-12345 --template /path/to/comment.md
```

## Sprints

```bash
# Active sprints
jira sprint list --table --plain --state active

# All sprints
jira sprint list --table --plain

# Issues in current sprint
jira issue list --plain -q "project = $PROJECT AND sprint in openSprints()"
```

## Links

```bash
# Link two issues
jira issue link ORIONINIT-100 ORIONINIT-200 "Blocks"

# Add remote web link (e.g., Confluence page)
jira issue link remote ORIONINIT-12345 "https://confluence.example.com/page/123" "ADR: Feature X"
```

## Custom Field Reference

> **IMPORTANT:** The `--custom` flag matches against the `name` column in `~/.config/.jira/.config.yml`, NOT the Jira field key. Using `--custom "customfield_10115=$TEAM_ID"` will be **silently ignored**. Always use the configured name (e.g., `--custom "Team=$TEAM_ID"`).

| Field | Custom Field ID | `--custom` Name | JQL Syntax | Description |
|-------|----------------|-----------------|------------|-------------|
| Team | `customfield_10115` | `Team` | `cf[10115] = $TEAM_ID` | From `jira.team_id` |
| Sprint | `customfield_10110` | `Sprint` | `sprint in openSprints()` | Sprint assignment |
| Story Points | `customfield_10111` | `story-points` | `"Story Points" is EMPTY` | Estimation |
| Acceptance Criteria | `customfield_10200` | — (use REST API) | — | Checklist (array of `{"name": "..."}`) |
| Epic Name | `customfield_10105` | — | — | Epic name field |
| Epic Link | `customfield_10109` | — | `"Epic Link" = KEY` | Parent epic |
| Parent Link | `customfield_10101` | — | — | SAFe parent link |
| Target Start | `customfield_10102` | — | — | Planning date |
| Target End | `customfield_10103` | — | — | Planning date |
| Flagged | `customfield_10328` | — | — | Impediment flag |
| DoD | `customfield_10400` | — | — | Definition of Done checklist |

### Team ID Lookup

Known teams are configured in `jira.known_teams` in config.yaml. Use the shared helper for quick lookups:

```bash
jira-lookup team "AD Planck"   # → 3667
jira-lookup whoami             # → kristapsdreija
jira-lookup teams              # List all known teams
```

## Issue Type Reference

| Type | ID | Subtask |
|------|----|---------|
| Epic | 10100 | No |
| Story | 10101 | No |
| Task | 10102 | No |
| Sub-task | 10103 | Yes |
| Bug | 10104 | No |
| Saga | 10200 | No |

## Error Handling

| Error | Cause | Fix |
|-------|-------|-----|
| `invalid character '<'` | API v3 endpoint returning HTML redirect | Add `version:` block to config (major: 10, minor: 3, patch: 16) |
| `The tool needs a Jira API token` | `JIRA_API_TOKEN` not exported | Source `.env` and export before command |
| `flag needs an argument` | Missing value for flag | Check flag syntax (e.g., `-a "name"` not `-aname` for strings with spaces) |
| `Error in the JQL Query` | Bad JQL syntax | Don't include `ORDER BY` in `-q`; quote field names with dots |
| `Received unexpected response '400'` | Malformed request | Use `--debug` to inspect the HTTP request |
| `Received unexpected response '403'` | Permission denied | Verify PAT has correct project permissions |
| `EOF` | Interactive prompt in non-TTY | Add `--no-input` flag |

## Known Limitations

1. **`jira release list`** — hits v3 API, may not work on Jira Server. Use direct curl as fallback:
   ```bash
   curl -s -H "Authorization: Bearer $JIRA_API_TOKEN" \
     "$JIRA_URL/rest/api/2/project/$PROJECT/versions" | \
     python3 -c "import sys,json; [print(f\"{v['name']} ({v.get('releaseDate','unreleased')})\") for v in json.load(sys.stdin) if not v.get('released',False)]"
   ```

2. **Acceptance Criteria (customfield_10200)** — this is a checklist plugin field. Cannot be set via `--custom` flag. Use direct REST API for create/update:
   ```bash
   curl -s -X PUT \
     -H "Authorization: Bearer $JIRA_API_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"fields":{"customfield_10200":[{"name":"Criterion 1"},{"name":"Criterion 2"}]}}' \
     "$JIRA_URL/rest/api/2/issue/ORIONINIT-12345"
   ```

3. **Issue transitions** — use `jira issue move`:
   ```bash
   jira issue move ORIONINIT-12345 "In Progress"
   ```

## Related Skills

- **jira-quick-story** — Rapid story creation from brief input (uses this skill's patterns)
- **jira-quick-bug** — Bug ticket creation from error reports
- **jira-story-refinement** — Enhance existing stories with AC and details
- **rdiff-product-info** — Product status queries using JQL patterns from here
- **jira-sprint-analysis** — Sprint health analysis
- **po-daily-triage** / **po-eod-cleanup** / **po-weekly-review** — PO workflow skills
