---
name: perf-reporting
version: "1.0.0"
description: "Use when running API performance tests from local Excel/CSV inputs, generating JMeter reports, executing concurrency scenarios, or rebuilding historical results."
user-invocable: true
argument-hint: "[API interface CSV/Excel path] [concurrency levels] [rounds] [mode baseline|peak|stress|soak] [run-config path optional]"
deps:
  internal: []
  external:
    - name: python3
      check: "python3 --version"
      install_hint: "Install Python 3 via system package manager or python.org"
    - name: jmeter
      check: "command -v jmeter"
      install_hint: "macOS: brew install jmeter; otherwise install Apache JMeter from https://jmeter.apache.org/download_jmeter.cgi"
---

# Performance Testing Skill (Regenerated)

## Skill Purpose

This skill provides a guided, repeatable workflow for API performance testing:
- Check local tool readiness first (JMeter and Python)
- Collect test input from editable templates (API list and test requirements)
- Initialize a standard performance workspace next to this skill
- Generate report folders for latest and historical outputs
- Keep global headers (for example token) in one configurable file
- Bundle the Python runner and rebuild scripts inside the skill itself
- Prepare run metadata for final summary and error analysis

## Skill Structure

```text
Performance Testing/
├─ SKILL.md
├─ inputs/
│  ├─ README.md
│  ├─ api-interface-template.csv
│  ├─ test-requirements-template.md
│  ├─ run-config.txt
│  └─ scenarios.csv
└─ scripts/
  ├─ build_and_run_from_excel.py
  ├─ precheck.sh
  ├─ rebuild_from_run.py
  ├─ init_perf_workspace.sh
  ├─ run_perf_with_history.py
  ├─ run_performance.sh
  └─ rebuild_report.sh
```

## What User Must Provide

Before execution, ask user to provide:
- API interface document based on template CSV (editable in Excel)
- Performance test requirements:
1. Multiple APIs run concurrent or single
2. Whether multi-round test is required
3. Concurrency per round
4. Baseline data source and data volume
5. Machine configuration used for the test
6. Test mode (baseline, peak, stress, soak, etc.)

## Local Environment Check (Required First)

Before running precheck, agent should auto-detect local JMeter path and use it directly.
If the agent can write local config, it should persist the detected path into `run-config.local.txt` automatically.

Recommended detection command:

```bash
command -v jmeter || ls -1 /opt/homebrew/bin/jmeter /usr/local/bin/jmeter "$HOME"/apache-jmeter-*/bin/jmeter 2>/dev/null | head -n 1
```

If a candidate is found:
- Use it directly for the current run.
- Prefer writing it into `JMETER_BIN` in `run-config.local.txt` automatically.

Detection should cover:
- PATH
- Homebrew/common install paths
- user-managed local folders under `~/Documents`, for example `~/Documents/Jmeter/.../bin/jmeter`

Only ask the user for a JMeter path when auto-detection fails.

Run precheck before any execution from the skill root directory:

```bash
bash scripts/precheck.sh run
```

Precheck validates:
- Python runtime availability (`python3` by default)
- JMeter availability (either `JMETER_BIN` or auto-detected local path)
- Required config variables
- Existence of API Excel/CSV input

Precheck should not require an extra user confirmation step when JMeter was auto-detected successfully.

If tool is missing, precheck prints guided install commands, the official JMeter download URL,
and a package recommendation based on the current OS:
- macOS / Linux: `apache-jmeter-xxxx.tgz`
- Windows: `apache-jmeter-xxxx.zip`

Official download page:

```text
https://jmeter.apache.org/download_jmeter.cgi
```

## Initial Setup

1. Create local config from template:

```bash
cp inputs/run-config.txt inputs/run-config.local.txt
```

2. Fill local values in `run-config.local.txt`.

Notes:
- `PERF_RUNNER_SCRIPT` is optional. Leave it empty unless you explicitly want to override the bundled runner.
- `PERF_REBUILD_SCRIPT` is optional. Leave it empty unless you explicitly want to override the bundled rebuild script.

3. Initialize workspace folders and templates:

```bash
bash scripts/init_perf_workspace.sh
```

This creates a folder next to skill directory:

```text
Performance Testing/performance-testing/
├─ Report/
│  ├─ latest-performance-report.html
│  ├─ ErrorAnalysis/
│  └─ History/
│     └─ run_<timestamp>/
│        └─ ErrorAnalysis/
└─ Scripts/
   ├─ global-headers.env
  ├─ global-headers-template.txt
   └─ run-summary-template.md
```

## Main Run

```bash
bash scripts/run_performance.sh
```

Custom env file path:

```bash
bash scripts/run_performance.sh /path/to/run-config.local.txt
```

During run, script writes a run metadata file including:
- Test baseline data description
- Machine spec
- Test mode
- Interface execution mode
- Concurrency and rounds

By default, `run_performance.sh` uses the bundled `run_perf_with_history.py` runner. It should not require the user to provide an external Python script path.

## Rebuild Existing Report

```bash
bash scripts/rebuild_report.sh
```

Use rebuild when existing JTL data is available and report template changed.

## Global Headers Configuration

Update unified header file before real execution:

```text
Performance Testing/performance-testing/Scripts/global-headers.env
```

Typical values:
- Authorization token
- Tenant headers
- Content-Type
- Custom trace headers

The bundled runner should read `AUTHORIZATION` from `performance-testing/Scripts/global-headers.env` automatically when present.

## Error Analysis Convention

- Global error summary directory:
  `Report/ErrorAnalysis/`
- Per-run error analysis directory:
  `Report/History/run_<timestamp>/ErrorAnalysis/`

When run fails, save:
- Command and exit code
- Error logs by scenario
- API-level error classification summary

## Security Rules

- Never hardcode personal IDs, usernames, local absolute paths, or tokens in committed files.
- Keep sensitive values only in `run-config.local.txt` and local header file.
- Redact token-like strings before sharing logs and screenshots.
- Do not keep any default personal bearer token in bundled Python scripts.

## Teammate Handoff (Minimal)

```bash
cp inputs/run-config.txt inputs/run-config.local.txt
bash scripts/init_perf_workspace.sh
bash scripts/precheck.sh run
bash scripts/run_performance.sh
```
