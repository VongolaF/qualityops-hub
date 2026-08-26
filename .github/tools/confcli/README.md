# confcli — Lightweight Confluence Server CLI

A lightweight Python CLI for Confluence Server REST API. Replaces MCP Atlassian Confluence tools with zero-context-cost Bash commands.

## Why

The MCP Atlassian integration registered 72 tool definitions (~18,000 tokens) at session start. Only 4 Confluence tools were ever used across 4 skills. `confcli` eliminates this overhead entirely — it's invoked via Bash tool calls with zero upfront token cost.

## Requirements

- Python 3.12+
- `requests>=2.31`
- `python-dotenv>=1.0`

## Setup

Preferred: recreate the local virtual environment from source whenever needed.

```bash
bash setup.sh
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

This script:

- creates `.venv/` next to the tool
- upgrades `pip`
- installs `confcli` in editable mode from the local source tree

The PowerShell script performs the same steps on Windows.

Verification helper:

```bash
python3 check_install.py
```

Manual equivalent:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
```

The script auto-loads credentials from `.env` (discovered via walk-up from tool location):

```
CONFLUENCE_URL=https://confluence.example.com
CONFLUENCE_PERSONAL_TOKEN=your_bearer_token
```

## Usage

```bash
# macOS / Linux
.venv/bin/confcli <command> <args>

# Windows PowerShell
.venv/Scripts/confcli.exe <command> <args>
```

For brevity, the examples below use `confcli` as shorthand for the platform-specific executable path above.

### Commands

| Command | Description |
|---------|-------------|
| `get <page_id>` | Fetch a page (text output or `--raw` JSON) |
| `search "<CQL>"` | Search pages via CQL query |
| `create` | Create a new page |
| `update <page_id>` | Update an existing page |
| `children <page_id>` | List child pages |
| `attach <page_id> FILE [FILE ...]` | Upload one or more attachments |
| `attachments <page_id>` | List attachments on a page |

### Examples

```bash
# Get page as readable text
confcli get 215381972

# Get page as raw JSON (includes body.storage, version, _links)
confcli get 215381972 --raw

# Search by title in a space
confcli search 'title ~ "RPU"' --space orioncn

# Create page from markdown file
confcli create --space orioncn --title "My Page" --parent 123456 --file /tmp/body.md --raw

# Update page with version comment
confcli update 789012 --file /tmp/updated.md --comment "Updated content"

# List children of a parent page
confcli children 215380775 --raw
```

## Features

- **Markdown to Confluence storage format** — `create` and `update` automatically convert markdown to Confluence storage format (headings, bold, italic, lists, code blocks, tables)
- **Storage format to text** — `get` (without `--raw`) converts Confluence HTML storage format to readable plain text
- **Auto `.env` loading** — loads via walk-up discovery or `python-dotenv` fallback
- **Bearer auth** — uses `Authorization: Bearer` header (self-hosted Confluence Server)
- **`--raw` flag** — outputs full JSON response for programmatic use

## Architecture

Package entry point: `src/confcli/main.py`. Key internal functions:

- `_markdown_to_storage()` — converts markdown to Confluence storage format XML
- `_storage_to_text()` — strips HTML tags for human-readable output
- `_get_config()` — loads and validates env vars

## Used By

Within this repository, `confcli` is the local Confluence CLI used by documentation and report-publishing flows, including the `confluence-docs` skill.

## Known Limitations

1. **Markdown conversion is basic** — handles headings, bold, italic, lists, code blocks, and simple tables. Complex macros (Jira issue macro, status lozenges, etc.) are not supported.
2. **No page deletion** — intentionally omitted for safety.
3. **Local install only** — this repository vendors the source; recreate `.venv/` locally instead of treating it as a checked-in runtime.

## Windows Notes

- `confcli` now forces UTF-8 stdout/stderr with replacement for unsupported characters, which avoids `UnicodeEncodeError` when printing page content in PowerShell with legacy code pages.
- If `python-dotenv` is not installed, fallback `.env` parsing now attempts multiple encodings (`utf-8-sig`, `utf-16*`, `cp1252`) to avoid decode failures on non-UTF-8 files.
- For best compatibility, install `python-dotenv` in the tool venv:

```powershell
.venv/Scripts/python.exe -m pip install python-dotenv
```
