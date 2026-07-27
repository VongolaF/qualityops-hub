---
name: testcase-validate
version: "1.0.0"
description: "Use when validating CSV or Markdown testcase assets for schema, required fields, test-type enums, numbering continuity, expected-step alignment, and duplicates."
metadata:
  tags:
    - testcase
    - validation
    - quality-gate
deps:
  internal: []
  external:
    - name: python3
      check: "python3 --version"
      install_hint: "Preinstalled on most systems, or install via Homebrew"
user-invocable: true
argument-hint: "[test-cases directory path or Markdown file path] [--single] [--duplicates-only] [--no-check-duplicates] [--format json]"
---

# Testcase Validation

Automatically validates testcase artifacts to ensure correct format, complete fields, and logical consistency.

Primary mode is **CSV-first**: validate `_index.csv` and canonical `testcases.csv` under `test-cases/` first.
`markdown-testcases/` is also supported as an optional input mode.

## When to Use

- After `test-cases/` generation is complete
- After merging multiple testcase sets and needing consistency checks
- As a pre-delivery quality gate
- As an automated CI pipeline check

## Prerequisites

```bash
python3 --version  # Requires Python 3.x
```

## Quick Reference

```bash
# CSV-first: validate full test-cases directory
python3 .github/scripts/testcases/validate.py "test-cases/"

# CSV-first: JSON output (CI-friendly)
python3 .github/scripts/testcases/validate.py "test-cases/" --format json

# Markdown single-file validation (optional input mode)
python3 .github/scripts/testcases/validate.py --single "markdown-testcases/{requirement-title}.md"

# Markdown directory validation (optional input mode)
python3 .github/scripts/testcases/validate.py "markdown-testcases/"

# Markdown duplicates-only check (optional input mode)
python3 .github/scripts/testcases/validate.py "markdown-testcases/" --duplicates-only

# Markdown validation without duplicate checks (optional input mode)
python3 .github/scripts/testcases/validate.py "markdown-testcases/" --no-check-duplicates

# Markdown directory JSON output (optional input mode)
python3 .github/scripts/testcases/validate.py "markdown-testcases/" --format json
```

## Validation Checks

| Check Item | Description |
|--------|------|
| CSV-first Schema | Validate required columns in `_index.csv`, required columns in `testcases.csv`, and existence of CSV file paths |
| `test_classification` | Validate execution routing field exists and value is legal in `_index.csv` |
| Requirement Trace Consistency | Validate `_index.csv.Linked Requirement` and feature CSV `Requirement ID` are TCID-aligned |
| Schema Format | Validate required fields such as `[Priority]`, `[Test Type]`, `[Test Steps]`, `[Expected Result]` |
| Required Fields | Priority, test type, test steps, and expected result must not be empty |
| Test Type Enum | Value must be in allowed enum set |
| Step Number Continuity | Step numbers must start at 1 and be continuous |
| Step/Expected Count Alignment | Number of test steps must equal number of expected results |
| Duplicate Detection | Detect cases with same title and highly similar steps |

## Execution Phases

### Phase 1: Identify Input

1. Determine target: `test-cases/` directory, single Markdown file, or Markdown directory
2. Resolve script path: `.github/scripts/testcases/validate.py`
3. Select options

### Phase 2: Execute Validation

```bash
cd <repo-root> && python3 .github/scripts/testcases/validate.py [--single] <target-path> [options]
```

### Phase 3: Interpret Results

- **Pass**: all checks passed with summary
- **Warning**: boundary cases or invalid-equivalence cases may be missing
- **Fail**: CSV contract, schema/required/enum/numbering/duplicate checks failed with precise locations and fix guidance

## Error Handling

| Scenario | Handling |
|------|---------|
| Single-file validation fails | Retry up to 3 times; if still failing, skip and log |
| Too many cases (>15/POINT) | Warn and suggest checking for redundant equivalence classes |
| Missing boundary cases | Warn and suggest adding boundary coverage |
| Missing invalid equivalence classes | Warn and suggest adding negative/error scenarios |
| `_index.csv` missing `test_classification` | Fail and require execution routing field |
| `_index.csv` inconsistent with feature CSV requirements | Fail and require traceability fix |
| Step numbers are not continuous | Fail and require renumbering |
| Test type not in enum | Fail and require valid enum value |
| Step/expected counts mismatch | Fail and require alignment |
| Script missing | Verify `.github/scripts/testcases/validate.py` path |

## Output

- Pass/fail summary
- Specific error location (filename + line number or testcase title)
- Fix suggestions
- Optional JSON output for CI consumption

## Integration Points

This skill is invoked by:
- `test-case-design` — post-generation validation in Phase 6
- `testing-orchestrator` — as a quality gate step
