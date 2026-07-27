---
name: prd-to-dev-autotest
version: "1.0.0"
description: "Use when running the fast local PRD-to-test workflow from knowledge files or folders through testcase generation and local execution against project code and localhost."
argument-hint: "[knowledge file path or knowledge folder path] (system/module/page/feature/code paths auto-detected; run all by default)"
user-invocable: true
deps:
   internal: [feature-testcase-from-codepoint, db-access, testcase-execution-runner]
   external: []
---

# PRD-to-Dev Automated Test Closed Loop

Use this skill when the user provides only a knowledge file, PRD file, or knowledge directory and expects a full closed loop:
code discovery -> testcase generation -> local execution -> result artifacts.

By default this skill orchestrates:

1. `feature-testcase-from-codepoint`
2. `db-access` (using `mode=setup` then `mode=query/schema`)
3. `testcase-execution-runner`

## Mandatory Sequence and Sub-skill Contract

`prd-to-dev-autotest` is an orchestration skill, not an arbitrary checklist. Unless the user explicitly provides ready-made testcase CSV assets, run in strict order:

1. Complete knowledge parsing and code-evidence convergence.
2. Generate formal testcase assets via `feature-testcase-from-codepoint` and write them to disk.
3. Complete DB preflight, connection confirmation, and reconciliation baseline via `db-access` (`mode=setup` -> `mode=query/schema`).
4. Only after the above is complete, open pages/login/enter modules.
5. Page execution must follow `testcase-execution-runner` rules, using only formal testcase assets as execution input.
6. Formal page automation must follow visible user interaction paths only (visible entry, visible tab, visible controls, visible button). Hidden DOM writes, wrong-selector hits on inactive tabs, or component-instance direct calls are diagnostic only and cannot be final formal conclusions.

Hard constraints:

1. Do not start free page exploration before testcase generation.
2. Do not write temporary observations as formal execution results unless corresponding `TCID` already exists in formal assets.
3. Do not replace formal `db-access` stage with ad-hoc scripts or one-off SQL; those can only be supplementary diagnostics.
4. If execution deviated (for example page-first then testcase-later, or data scenarios before DB baseline), do not close this run as a complete result. Return to the correct phase and continue.
5. If automation did not hit the user-visible page state (for example still on Overview, inactive tab, or overlay-covered state) but still triggered real requests/data mutations in hidden DOM, treat as automation drift. Fix selectors/visibility and re-run; do not write direct formal failure conclusions.

## Quick Usage

Recommended prompts:

- "Use `prd-to-dev-autotest`; knowledge folder is `prd/entry_download/`; auto-discover frontend/backend code and run all cases."
- "Use `prd-to-dev-autotest`; knowledge file is `prd/xxx.md`; auto-detect features and code, run full localhost regression."

Goal is to avoid forcing users to manually provide system/module/page/feature/code paths. The skill should automatically:

1. Read knowledge files and extract feature points, page objects, API clues, business rules, and validation criteria.
2. Auto-discover related implementation code in accessible frontend/backend directories.
3. Generate formal testcase assets from knowledge evidence + code evidence and persist CSV + mindmap outputs.
4. Connect default dev read-only DB and prepare reconciliation samples and cross-check baselines.
5. Open `http://localhost:8080/` and enter target module on `TEST-BOARD` only after testcase and DB preparation are complete.
6. Execute all formal testcases.
7. Produce execution result, report, defect log, and evidence directory.

## Default Behavior

- Base URL: `http://localhost:8080/`
- Default DB project: `default`
- Default DB environment: `dev`
- Default DB operation: `read`
- Default board: `TEST-BOARD`
- Default testcase root: `testcase/`
- Default execution scope: `all`
- Default input mode: `knowledge file/folder only`
- Default code discovery scope:
  - current workspace
  - frontend directories in current workspace
  - backend directories in current workspace
  - sibling candidate code directories matching business keywords
- Default browser strategy:
  - Use internal browser first for structural page interactions (layout/filter/table/state flow)
  - For download/export/save flows, if internal browser requires manual save, cannot keep artifacts, cannot access localhost, or cannot reliably verify real download results, switch to user’s logged-in external browser for formal verification
  - External-browser switch is not a downgrade for download scenarios, but must be documented in output with reason/browser/session-reuse method

Unless explicitly overridden by user, apply the defaults above.

## Minimum Input

Required:

- At least one PRD/knowledge file path, or one knowledge directory path

Optional:

- Existing testcase CSV path
- Special board/role/environment requirements
- Explicit system/module/page/feature scope (only when overriding auto-discovery)

Not required by default:

- system name
- module name
- page name
- feature description
- frontend code path
- backend code path
- execution scope

## Auto-Discovery Rules

### 1. Knowledge Input Expansion

1. If input is a single file, read it directly.
2. If input is a directory, recursively read test-related knowledge files, prioritizing:
   - `*prd*.md`
   - `*dev-guide*.md`
   - `*review-checklist*.md`
   - other markdown/text knowledge files
3. Merge and de-duplicate multi-file content into one unified knowledge context.

### 2. Knowledge Extraction

Extract:

- titles, headings, sections
- system/module/page/sub-page names
- button/field/table-header/dialog names
- keywords for download/export/template/attachment/filename
- route paths, API paths, enums, states
- role, permission, board, org, filters
- implementation hints from review checklist/dev guide
- exception branches, boundary conditions, preconditions, acceptance criteria

### 3. Frontend/Backend Code Search

Use extracted clues to search code and build evidence links.

Frontend priority:

- `src/views/`
- `src/components/`
- `src/api/`
- `src/router/`
- `src/store/`
- `src/utils/`
- i18n/constants/config files

Backend priority:

- `controller`
- `service`
- `manager`
- `facade`
- `repository` / `mapper`
- implementations related to download/export/file-stream/template/OSS/file service

### 4. Candidate Ranking

Priority order:

1. Exact match with page/button text from knowledge files
2. Exact match with API/route paths from knowledge files
3. Direct download/export/filename-rule implementations
4. Backend implementations traceable from frontend API call chains
5. High-similarity candidates by folder naming/import relations/neighbor modules

### 5. Minimal Follow-up Questions

Do not ask user for code paths unless:

- no usable code found in workspace or sibling directories
- frontend/backend repositories missing and closed-loop cannot be formed
- too many candidates and no executable convergence possible

If needed, ask only minimum required info (for example backend repository folder name).

## Usage Constraints

### SSO and Credential Constraints

1. Never write plaintext account/password into:
   - skill files
   - repository code
   - testcase files
   - execution result files
   - defect logs
2. Even if user provides plaintext credentials in chat, use them only temporarily in current session and never persist in workspace files.
3. Long-lived credentials must use external secure channels:
   - local environment variables
   - external secret manager
   - one-time manual login with session reuse

### Recommended Login Order

1. Reuse logged-in browser session first.
2. If not logged in, ask user to complete one manual SSO login and continue.

### Default Board Requirement

1. Confirm board is `TEST-BOARD` after login.
2. If not on `TEST-BOARD` and page supports switching, switch before execution.
3. If board switch fails or board not found, mark related cases as `Blocked`.

### Page and DB Consistency Requirements

1. For data-centric features (list/detail/stats/filter/export/state flow), validate page and `default/dev` DB results together by default.
2. For data scenarios, page success or file download success alone is insufficient for `Passed`; both page evidence and DB reconciliation evidence are required.
3. If page/export and DB results are inconsistent, mark `Failed` and record mismatch fields, sample primary keys, and filter conditions.
4. If DB connection/sample/reconciliation is not possible, data scenarios must not be marked `Passed`; mark `Blocked` or `Failed` as appropriate.

### Browser and Download Strategy

1. Internal browser is preferred for in-page evidence; external browser is preferred for real-download/save-dialog/download-folder/blob-export paths closer to real user environment.
2. If internal browser repeatedly requires manual `Save`, do not continue using it as main formal download path; switch to external browser and continue same `TCID` verification.
3. If internal browser cannot access `localhost`/`127.0.0.1` or download evidence is unstable, stop repeating same-tool retries and quickly validate external session reuse.
4. If Playwright/Safari WebDriver/other browser drivers are unavailable, prefer existing external browser session reuse over long driver setup blocking.
5. For download `TCID`, click success alone is not sufficient for `Passed`; cross-validate downloaded content, API response body, and DB results.
6. For all formal page automation, always prioritize visible user operations and confirmed page state transition before input/save/screenshot; do not rely on hidden DOM presence.

### Practical Local Execution Lessons

1. For blob downloads, check `Content-Type`; `application/json` blob often means business error, not success.
2. If downloaded file format differs from expectation, parse by actual format (for example `xls` vs `xlsx`).
3. After formal DB phase is complete, using page `access-token` plus real download request body for supplemental local download API verification is allowed only as supporting evidence; it cannot replace formal page execution or formal DB phase.
4. With external browser automation helpers, target page by exact URL match, not only front window/active window.
5. For large exports/slow APIs/repeated-click verification, allow sufficient wait windows before request/download/loading statistics.
6. For download exceptions where page message comes from blob JSON error body, prioritize recording business message, filter criteria, API response body, and DB hit count.
7. For pages with tabs/drawers/overlays/`v-show`, verify targeted controls are currently visible and user-operable; otherwise hidden-DOM request triggers can produce contradictory screenshot/page/data conclusions.
8. If screenshot stays on wrong page while requests and DB already changed, first investigate selector hitting hidden elements or inactive tabs before concluding product defects.

## Execution Flow

### Phase 1: Read Knowledge and Auto-Identify Scope

1. Read user-provided knowledge/PRD file or directory.
2. If directory input, collect and merge all knowledge files.
3. Auto-identify:
   - system
   - module
   - page
   - feature point
   - key business rules
   - page-entry clues
   - API clues
   - data validation points
4. Search frontend/backend code for candidate implementations and output evidence hits.
5. Build mapping: knowledge item -> code evidence -> testable point.
6. If user already provides testcase CSV, skip testcase generation and go directly to DB prep and execution.
7. If key rules are missing:
   - try to supplement from sibling knowledge files, `knowledgebase/`, and code
   - if still missing, ask minimum targeted questions

### Phase 2: Generate Testcases

If no existing CSV is provided, generate by `feature-testcase-from-codepoint` rules:

- testcase CSV
- mindmap markdown

Phase principles:

1. Generate formal testcase assets from knowledge + code evidence.
2. Produce formal CSV assets, not temporary notes.
3. Produce mindmap source file together with CSV.
4. Run CSV Excel normalization script after write.
5. Inherit full `feature-testcase-from-codepoint` requirements (columns, encoding, normalization, self-check, disk write) and append by feature blocks in one CSV.
6. Before phase end, obtain one final testcase file path for formal consumption in Phase 5.
7. Before formal testcase assets are written, do not open pages for formal execution, do not perform formal DB reconciliation, and do not generate execution results/reports.

Default artifacts:

- `<test-root>/testcases.csv`
- `<test-root>/testcases_mindmap.md`

If page exploration happened before Phase 2 completion, treat it as supplementary evidence only; restart formal execution from generated assets.

### Phase 3: Prepare DB Reconciliation Baseline

1. Validate `.github/config/db-access/connections.yaml`.
2. If DB prerequisites are missing, run `db-access (mode=setup)`.
3. Connect `default/dev` read-only DB via `db-access` (`mode=query/schema`).
4. DB purpose:
   - prepare real filter samples
   - validate counts/key fields/state transitions
   - cross-validate export/query/echo-back/permission boundaries
5. For data-centric features, establish reconciliation mapping before execution: page conditions -> DB query baseline -> expected result fields, at least covering counts, key fields, state values, and filter-hit sets; include export content when applicable.
6. Default is no write operations.
7. Treat this phase as full execution of unified `db-access` skill and obey config checks/default-env resolution/read-only-first/output constraints.
8. Do not replace this phase with ad-hoc scripts or direct temporary drivers; supplementary diagnostic scripts are allowed only after formal DB phase and must be explicitly marked as supplementary evidence.

If feature does not depend on real DB data, DB cross-check may be skipped with explicit reason.

### Phase 4: Open Local Environment and Enter Target Module

Prerequisites before entering Phase 4:

1. Formal testcase assets already exist and path is confirmed.
2. DB reconciliation baseline for data scenarios is ready, or DB-skip reason is explicitly declared.
3. Execution intent is confirmed as formal execution, not temporary exploration.

If any prerequisite is missing, do not start formal page execution.

1. Open `http://localhost:8080/`.
2. If local service is unreachable:
   - use existing local startup command in related frontend project directory
   - default command: `npm run serve`
3. If SSO page appears:
   - try session reuse first
   - then external env credentials
   - lastly ask user for one-time manual login
4. After login:
   - confirm board is `TEST-BOARD`
   - open auto-identified module entry
   - if testcase has `Open Path` / `Entry Path`, prioritize path columns
5. If execution is download/export-focused and internal browser cannot verify real downloads stably, switch to external browser in this phase while keeping same formal assets, DB baseline, and `TCID` order.

### Phase 5: Execute Automated Tests

Follow `testcase-execution-runner` constraints.

1. Execute all `TCID` in formal assets by default.
2. Shrink scope only when user explicitly requests.
3. Execute by `TCID` group; any failed step marks `TCID` as `Failed`.
4. Treat this phase as full `testcase-execution-runner` execution using Phase 2 assets or user-provided formal CSV.
5. Do not perform free clicking/temporary validation/download sampling first and backfill as formal result; if that happened, re-run by `TCID` after assets are ready.
6. For non-data scenarios, at least one of these is required for `Passed`:
   - real browser interaction evidence
   - real downloaded file or page-state evidence
   - real DB cross-check evidence
7. For data scenarios, validate page and dev DB together for applicable dimensions:
   - list counts
   - key field values
   - state values or transitions
   - filter-hit sets
   - export content vs DB consistency
8. If page and DB are inconsistent, mark `Failed` even if page interaction succeeded.
9. If page execution happened but DB reconciliation cannot be completed, data scenarios cannot be `Passed`; mark `Blocked` or `Failed` with missing prerequisite details.
10. For download/export `TCID`, if file path capture is unstable, include one or more supplementary evidence items:
   - actual download request body and response type
   - parsed export file content
   - parsed error JSON blob
   - real artifact count in download directory
11. For repeated-click/concurrency/debounce `TCID`, wait sufficiently before counting effective request volume; avoid false pass caused by early script termination.

### Phase 6: Write Result Artifacts

Default output goes to testcase source directory; never overwrite source testcase assets.

Required:

1. `<source-file>_execution_result.csv`
2. `<source-file>_execution_report.md`

Recommended when failures exist:

3. `<source-file>_defects.md`

If run produces real downloads/screenshots/helper exports, store under:

- `execution_<YYYYMMDD>/`

## Output Requirements

After execution, always return:

1. Input summary:
   - knowledge file/folder path
   - auto-identified system/module/page/feature
   - auto-identified frontend/backend code paths
   - testcase file used
   - whether execution used user-provided assets or newly generated assets
2. Environment summary:
   - base URL
   - board
   - DB project/environment
   - SSO mode (session reuse / env vars / manual login)
   - whether `feature-testcase-from-codepoint` -> `db-access` -> `testcase-execution-runner` sequence was completed
3. Page/DB reconciliation summary:
   - reconciled scenarios
   - reconciliation dimensions
   - consistent scenario count
   - inconsistent scenario count
   - unreconciled scenarios and reasons
4. Execution stats:
   - `Passed`
   - `Failed`
   - `Blocked`
   - `Not Run`
5. Result artifact paths
6. Failure list and suggested defect titles
7. Blockers and missing prerequisites
8. Suggested rerun subset

## Applicable Scenarios

- User provides only PRD/knowledge file(s) and wants one-click flow: code discovery -> testcase generation -> local execution -> report outputs
- User wants regression on local `localhost:8080` with `TEST-BOARD`
- User wants read-only DB validation included in execution evidence chain

## Not Applicable Scenarios

- Cases requiring plaintext SSO credentials to be written into repository files
- Cases where only code reading is possible but page cannot be started and no real interaction can be performed
- Cases where neither workspace nor sibling directories contain target frontend/backend code and user refuses to provide repository locations
- Cases requiring DB write operations without explicit confirmation

## Example Triggers

- "Use `prd-to-dev-autotest`; knowledge folder is `prd/entry_download/`; auto-discover code and run all cases."
- "Use `prd-to-dev-autotest`; knowledge file is `prd/entry_download/entry-download-prd.md`; auto-detect features and code, run full regression on localhost:8080."
- "Existing testcase CSV is ready; use `prd-to-dev-autotest`, skip generation, auto-discover code, connect dev DB, and execute all cases on localhost."
