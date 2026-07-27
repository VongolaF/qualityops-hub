---
name: confluence-docs
version: "1.0.0"
user-invocable: true
description: Use when creating Confluence pages, managing documentation, or organizing knowledge base content and meeting notes
argument-hint: "[operation get|search|create|update|children] [space/page ID/title/parent ID] [markdown file optional]"
deps:
  internal: []
  external:
    - name: confcli
      check: "python3 .github/tools/confcli/check_install.py"
      install_hint: "macOS/Linux: bash .github/tools/confcli/setup.sh; Windows PowerShell: powershell -ExecutionPolicy Bypass -File .github/tools/confcli/setup.ps1"
      source_path: ".github/tools/confcli"
---

# Confluence Documentation (via confcli)

## Overview
Use `confcli` (lightweight Confluence Server CLI) for documentation management. All Confluence operations are executed via Bash commands; MCP tools are not required.

## When to Use

- Create product documentation
- Write meeting notes and decisions
- Maintain knowledge-base articles
- Organize requirements and specifications
- Publish roadmap and planning updates

## When Not to Use

- **ADR creation** - use `po-adr` (handles parent page + Jira remote links)
- **PI status publishing** - use `jira-pi-status` (handles PI page hierarchy)

## Prerequisites

`confcli` auto-loads environment variables from `.env` (searching upward from current directory). Required variables:

| Variable | Description |
|------|------|
| `CONFLUENCE_URL` | Confluence base URL |
| `CONFLUENCE_PERSONAL_TOKEN` | Bearer token for authentication |

This repository does not commit `confcli` runtime virtual environment folders. If `.github/tools/confcli/.venv` is missing, run:

```bash
bash .github/tools/confcli/setup.sh
```

You can also verify installation health with:

```bash
python3 .github/tools/confcli/check_install.py
```

**Invocation pattern:**
```bash
# macOS / Linux
.github/tools/confcli/.venv/bin/confcli <command> <args>

# Windows PowerShell
.github/tools/confcli/.venv/Scripts/confcli.exe <command> <args>
```

## Quick Reference

| Task | CLI Command |
|------|---------|
| Get page | `confcli get <page-id>` |
| Get page (JSON) | `confcli get <page-id> --raw` |
| Search pages | `confcli search "<CQL>" [--space SPACE_KEY] [--limit N]` |
| Create page | `confcli create --space SPACE_KEY --title TITLE [--parent PARENT_ID] --file CONTENT.md` |
| Update page | `confcli update <page-id> --file CONTENT.md [--comment NOTE]` |
| List children | `confcli children <page-id>` |

**Note:** In examples below, `confcli` is shorthand for the full invocation path above.

## Core Operations

### Get Page

```bash
# Human-readable output (HTML removed; title + plain text content)
confcli get 123456

# Full JSON (for programmable usage: body.storage, version, _links, ancestors)
confcli get 123456 --raw

# Custom expand fields
confcli get 123456 --raw --expand "body.storage,version,space"
```

### Search Page

```bash
# Search by title
confcli search 'title = "Sprint Planning Notes"' --space orioncn

# Wildcard title search
confcli search 'title ~ "RPU*"' --space orioncn

# Recent pages in a space
confcli search 'space = orioncn AND type = page' --limit 10

# Full JSON output
confcli search 'title ~ "ADR"' --space orioncn --raw
```

### Create Page

```bash
# Create from a markdown file
cat > /tmp/page-body.md << 'EOF2'
# Meeting Notes — 2026-03-09

## Attendees
- Alice, Bob, Charlie

## Decisions
- Approved migration to confcli
EOF2

confcli create --space orioncn --title "Meeting Notes — 2026-03-09" \
  --parent 123456 --file /tmp/page-body.md --raw
```

The `--raw` flag returns JSON including the created page `id` and `_links`.

**Inline body (for short content):**
```bash
confcli create --space orioncn --title "Quick Note" \
  --body "This is a short note created via confcli." --raw
```

### Update Page

```bash
# Update body from file
confcli update 789012 --file /tmp/updated-body.md --comment "Updated sprint notes"

# Update body inline
confcli update 789012 --body "Replaced content" --comment "Simplified page"

# Update title only (confcli still requires body input for update)
confcli update 789012 --title "New Title" --file /tmp/same-body.md
```

**Note:** `confcli update` auto-increments page version. The `--comment` flag sets a version comment visible in Confluence history.

### Programmatic Update via curl (when confcli returns HTTP 401)

`confcli` depends on `requests`; in some proxy/TLS environments it may return HTTP 401 despite a valid token. If `confcli update` fails with 401, bypass via direct `curl`:

```bash
source .env

# Step 1: get current version number
VERSION=$(curl -s \
  -H "Authorization: Bearer $CONFLUENCE_PERSONAL_TOKEN" \
  -H "Accept: application/json" \
  "$CONFLUENCE_URL/rest/api/content/<PAGE_ID>?expand=version" \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['version']['number'])")

# Step 2: build payload
python3 -c "
import json
body = open('/tmp/updated_body.html').read()
payload = {
    'version': {'number': $VERSION + 1},
    'title': 'My Page Title',
    'type': 'page',
    'body': {'storage': {'value': body, 'representation': 'storage'}}
}
json.dump(payload, open('/tmp/payload.json','w'))
"

# Step 3: PUT
curl -s -w "\nHTTP:%{http_code}" \
  -X PUT \
  -H "Authorization: Bearer $CONFLUENCE_PERSONAL_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -d @/tmp/payload.json \
  "$CONFLUENCE_URL/rest/api/content/<PAGE_ID>"
```

### Confluence Storage Escaping Rules

Confluence stores page body as XHTML (`representation: storage`). When building HTML programmatically, escape before sending:

| Context | Raw | Escaped |
|---------|-----|---------|
| `&` inside `href="..."` | `&foo=bar` | `&amp;foo=bar` |
| `<` / `>` in text nodes | `<tag>` | `&lt;tag&gt;` |
| `"` inside attributes | `"val"` | `&quot;val&quot;` |

**Common trap:** URLs with query params (`?file=s3://...&workspace=foo`) contain `&` that must be `&amp;` in `href`. Raw `&` can cause HTTP 400.

**Fix:** escape `&` in all `href` attributes before payload write:

```python
import re

def escape_hrefs(html: str) -> str:
    def _escape(m):
        val = re.sub(r'&(?!amp;)', '&amp;', m.group(1))
        return f'href="{val}"'
    return re.sub(r'href="([^"]+)"', _escape, html)

body = escape_hrefs(body)
```

### List Child Pages

```bash
# List children of a parent page
confcli children 215380775

# JSON output (includes page IDs for further operations)
confcli children 215380775 --raw
```

## Documentation Structure

```text
Product Space
├── Product Vision
├── Roadmap
├── Requirements
│   ├── Epic 1
│   └── Epic 2
├── Meeting Notes
│   ├── Sprint Planning
│   └── Retrospectives
└── Decision Records
    ├── ADR-001
    └── ADR-002
```

## Search Patterns (CQL)

```sql
-- Find requirements
title ~ "Requirements" AND space = orioncn

-- Recent meeting notes
title ~ "Meeting" AND space = orioncn

-- Decision records
title ~ "ADR" AND space = orioncn

-- Pages under a specific parent
ancestor = 123456 AND type = page
```

## Common Workflows

### 1. Meeting Notes
Create pages under Meeting Notes with:
- attendees
- agenda items
- decisions made
- action items with owners

### 2. Requirement Documents
Create child pages under Requirements for:
- user stories
- acceptance criteria
- technical notes
- dependencies

### 3. Architecture Decision Records (ADR)
For ADR creation, prefer `po-adr` (handles ADR template, parent page, Jira remote links). Use `confluence-docs` for non-ADR documentation.

## Page Templates

### Meeting Notes Template
```markdown
# Meeting: [Title] - [Date]

## Attendees
- [Name]

## Agenda
1. [Item]

## Discussion
[Notes]

## Decisions
- [Decision]

## Action Items
- [ ] [Task] - [Owner] - [Due]
```

### ADR Template
```markdown
# ADR-[XXX]: [Title]

## Status
Proposed / Accepted / Deprecated

## Context
[Background]

## Decision
[What was decided]

## Consequences
[Impact of decision]
```

## Best Practices

- Use consistent page hierarchy
- Include table of contents for long pages
- Link related pages with wiki markup
- Apply proper page restrictions
- Version important decisions
- Archive outdated content

## Error Handling

| Error | Cause | Fix |
|-------|-------|-----|
| `CONFLUENCE_URL not set` | Missing env var | Ensure `.env` has `CONFLUENCE_URL` |
| `CONFLUENCE_PERSONAL_TOKEN not set` | Missing env var | Ensure `.env` has `CONFLUENCE_PERSONAL_TOKEN` |
| HTTP 403 | Token expired or lacks permissions | Refresh PAT in `.env` |
| HTTP 401 via `confcli` | `requests` proxy/TLS mismatch in current network env | Use curl fallback above |
| HTTP 404 | Page ID not found | Verify page ID exists and permissions |
| `--parent` page not found | Invalid parent ID | Use `confcli children` or `confcli search` |
| Title conflict on create | Same title already exists in target space | Search first, then `update` instead of `create` |

## Related Skills

- **po-adr** - ADR creation with Jira remote linking (uses confcli under the hood)
- **jira-pi-status** - PI status report publishing to Confluence
- **jira-management** - Jira operations (separate from Confluence)
