---
name: testcase-execution-runner
version: "1.0.0"
description: "Use when executing existing CSV or Markdown testcase assets, filtering by TCID or priority, capturing real interaction evidence, and reporting Passed/Failed/Blocked results."
argument-hint: "[testcase file path] + optional scope (P0/P1/P2/stress/smoke/specific TCID) + optional environment (URL/start command/account prerequisites)"
user-invocable: true
deps:
   internal: []
   external: []
---

# Testcase Execution and Result Writeback

Use this skill when testcases already exist and the user wants you to run them (regression, smoke, or stress), then produce execution results.

## Goals

1. Read and understand existing testcase files.
2. Identify execution scope, environment prerequisites, and gaps.
3. Execute or verify testcases using real runtime evidence.
4. Produce traceable execution artifacts without overwriting original testcase assets.

## Minimum Input

Required:

- At least one testcase file path

Optional:

- Scope: `P0`, `P1`, `P2`, `stress`, `smoke`, `specific TCID`
- Target environment: URL, startup command, module entry
- Authenticated browser session (for SSO-protected environments)
- Account/role prerequisites
- Output directory
- Failed-only rerun mode

## SSO-Protected Environments

When target environments are protected by SSO, prefer this strategy:

1. Reuse the currently logged-in browser session directly.
2. If the user is willing, let the user complete one SSO login and navigate to the target module first, then take over execution.
3. If automated login is unavoidable, accept credentials for this session only and never store plaintext account/password in:
   - skill files
   - repository code
   - testcase assets
   - execution result files
4. For long-lived credentials, recommend environment variables or an external secret manager instead of workspace files.

## Supported Source Formats

### Format A: Lightweight Test-Point CSV

Typical file:

- `src/views/entries/entry_test_cases.csv`

Columns:

- `ID`
- `Category Title`
- `Test Scope`
- `Module`
- `Priority`
- `Preconditions`
- `Steps`
- `Expected Result`
- `Open Path` (optional)

Parsing rules:

- Each row is one independent testcase
- `ID` maps directly to `TCID/Case ID` in result files
- If `Open Path` exists, open that route first, then execute steps

### Format B: Formal Test Asset CSV

Typical file:

- `testcase/Workspace/Entries/[Entries]【Entry】Create-Edit-Approve-Share-Sign-Print-E2E.csv`

Columns:

- `TCID`
- `Test Summary`
- `Action`
- `Result`
- `Open Path` / `Entry Path` (optional)
- other shared fields

Parsing rules:

- Consecutive rows with same `TCID` are one complete scenario
- First row usually includes scenario title and preconditions
- Later rows with empty `Test Summary` are continuation steps
- Any failed step marks the whole `TCID` as `Failed`
- If first row includes `Open Path` or `Entry Path`, open that route first

## Path-Column Conventions

When testcase assets provide page-entry paths, consume that column first instead of inferring entries from natural language steps.

Recommended conventions:

- Lightweight CSV uses `Open Path`
- Formal CSV uses `Open Path` or `Entry Path`
- Store relative routes only (no domain), for example `/entries?id={entryId}`
- Build final URL as `baseUrl + Open Path`

Placeholder conventions:

- `{entryId}`: editable entry record ID
- `{detailId}`: detail-state entry record ID
- `{groupId}`: knowledge-management group ID
- `{folderId}`: knowledge-management folder ID

If placeholders are present but values are missing in current execution context:

- Try resolving from preconditions, existing browser state, or recent successful testcase context
- If still unresolved, mark testcase as `Blocked` and state exactly which path parameter is missing

## Execution Principles

1. Do not mark `Passed` without real execution, real interaction, or verifiable evidence.
2. Conclusions from code-reading alone are auxiliary only; if environment cannot run, mark `Blocked`.
3. Original testcase files are read-only; never overwrite source assets.
4. For failed cases, record actual result, reproduction steps, impact scope, and suggested defect title.
5. For stress tests, focus on duplicate requests, duplicate versions, dirty data, white screen, freeze, non-closing loading state, and route interruption inconsistencies.
6. Never write sensitive secrets to result files; record only role or masked account identifier.

## Browser Execution Strategy

1. Prefer internal browser for in-page validation: layout, filters, tables, field echoes, standard button interactions.
2. For download/export/save-dialog/download-folder verification, if internal browser requires manual save clicks, cannot stably access localhost, cannot preserve downloaded artifacts, or cannot reliably observe real download results, switch to user’s logged-in external browser quickly.
3. Switching to external browser for download scenarios is acceptable and not a downgrade; document the reason, browser used, and session-reuse method in execution results.
4. For download-related `TCID`, successful click alone is insufficient for `Passed`; cross-validate with downloaded content, API response, artifact count, and database state.
5. Formal UI automation must follow visible user-operable paths: click visible entries/tabs/buttons and type into visible active inputs. Do not treat hidden DOM, component internals, or non-visible controls as formal execution paths.
6. For pages using `v-show`, drawers, modal overlays, collapsible zones, or tabs, element presence in DOM does not mean user-operable state. Verify control visibility and correct page state before input/click/screenshot/result decisions.
7. If script modifies hidden DOM values, triggers input/change directly on hidden nodes, clicks hidden buttons, or uses selectors that hit non-active tabs, treat outcome as diagnostic only. Re-run through visible interaction path before finalizing formal execution results.

## Execution Flow

### Phase 1: Confirm Execution Boundaries

1. Read testcase files provided by the user.
2. Confirm scope filter:
   - If `P0/P1/P2` provided, filter by priority.
   - If `stress/smoke` provided, filter by title/category/module keywords.
   - If `specific TCID` provided, execute only matching scenarios.
3. Confirm environment executability:
   - URL provided: start browser execution directly.
   - Startup command provided: start environment first.
   - Authenticated browser session available: reuse it and avoid redundant login.
   - Path column exists in testcase: prioritize `baseUrl + Open Path/Entry Path`.
   - If user says they can navigate manually, wait for user to bring page to target module and continue.
   - If neither URL nor startup command exists, ask only minimal required questions.

### Phase 2: Build Execution Plan

1. Execute `P0` first, then `P1`, then `P2`.
2. For stress tests, default sequence:
   - high-frequency repeated clicks
   - extreme data volume
   - exception recovery
   - concurrency and interruption
3. During execution, record:
   - testcase ID
   - title
   - precondition status
   - real actions
   - actual result
   - status: `Passed` / `Failed` / `Blocked` / `Not Run`

### Phase 3: Execute Testcases

1. Prefer browser tools for Web UI scenarios.
2. For download/export scenarios, prioritize verifiable real download outcomes over toolchain uniformity; switch to external browser when internal browser is unstable for those flows.
3. Use terminal tools when needed for frontend startup, logs, or API re-entry observation.
4. For formal CSV assets:
   - execute by `TCID` groups
   - verify each step
   - any failed step marks `TCID` as `Failed`
5. For lightweight CSV assets:
   - execute row by row
   - record per-row results
6. For stress tests, additionally observe:
   - duplicate save/submit
   - duplicate version or approval flow
   - UI freeze, white screen, stuck overlays
   - erroneous submit after screenshot failure
   - broken state after refresh/back/close
   - cross-remote-search result contamination
7. For repeated-click/debounce/slow-API/large-export scenarios, allow enough wait window before counting request volume, download artifacts, and loading recovery. Avoid false pass due to early script termination.
8. For user-like click behavior, prefer real visible-element clicks and focused input paths. Do not default to low-level synthetic pointer/mousedown/mouseup sequences; use only as fallback diagnostics when real clicks are unavailable.

### Phase 4: Record Results and Defects

Default output directory is the same folder as the testcase source; if user specifies another output directory, use user choice.

Must generate:

1. Execution report:
   - reference [execution report template](./assets/execution-report-template.md)
2. Execution result CSV:
   - reference [execution result template](./assets/execution-result-template.csv)

When failures exist, it is recommended to additionally generate:

3. Defect log:
   - reference [defect template](./assets/defect-log-template.md)
4. Detailed developer solution document:
   - for each confirmed defect, generate one implementation-ready solution markdown covering root cause, change points, implementation steps, regression scope, and acceptance method
5. Evidence screenshots:
   - for each `Failed` defect, add at least one accessible screenshot; prioritize page screenshot, download-folder screenshot, devtools key-state screenshot, or evidence-overlay screenshot
   - if screenshots cannot be obtained, explicitly state reason in defect log

Output naming rules:

- `<source-file>_execution_report.md`
- `<source-file>_execution_result.csv`
- `<source-file>_defects.md`
- `<Defect ID>_solution.md` or `<source-file>_defect_solutions.md`
- evidence screenshots or helper artifacts under `execution_<YYYYMMDD>/`

Status definitions:

- `Passed`: executed with real evidence and result matches expectation
- `Failed`: executed with real evidence and result does not match expectation
- `Blocked`: execution cannot continue due to environment/permission/dependency gaps
- `Not Run`: not included in current scope

### Phase 5: Final Consolidation

After execution, always return:

1. Input summary: file paths, scope, environment info
2. Execution metrics: Passed / Failed / Blocked / Not Run counts
3. Result artifact paths
4. Failure list and suggested defect titles
5. Blockers and missing prerequisites
6. Suggested rerun subset

## Result Artifact Requirements

### Execution Result CSV

Must include at least:

- `TCID`
- `Test Summary`
- `Status`
- `Priority`
- `Actual Result`
- `Evidence`
- `Defect ID`
- `Executed At`
- `Notes`

Requirements:

- use real newlines; do not write literal `\n`
- apply standard CSV escaping for comma/newline/double-quote fields
- for Excel usage, prefer `UTF-8 with BOM + CRLF`

### Execution Report

Must include at least:

- test scope
- environment information
- summary statistics
- failed testcases
- blocked items
- conclusions and rerun suggestions

### Defect Log

Each defect must include at least:

- related testcase
- defect title
- reproduction steps
- expected result
- actual result
- impact scope
- evidence
- evidence screenshot path
- corresponding solution markdown path

## Hard Constraints

- Never mark unexecuted work as passed.
- Never change testcase expectations to fit observed behavior.
- Never omit actual results for failed cases.
- Never overwrite source testcase steps or expected results.
- Never write plaintext account/password into skill files, repository, testcase assets, or result files.
- If environment is not executable, explicitly mark `Blocked` with clear reason.

## Example Triggers

- "Use testcase-execution-runner to execute stress testcases in src/views/entries/entry_test_cases.csv against http://localhost:8080."
- "Run `P0 + stress` cases in testcase/Workspace/Entries/[Entries]【Entry】Create-Edit-Approve-Share-Sign-Print-E2E.csv and output result artifacts."
- "Rerun failed entry cases only, execute `TCID=68-79`, and write results into the original directory."
- "Environment needs SSO first; I will login and navigate to target module manually, then continue with testcase-execution-runner."
