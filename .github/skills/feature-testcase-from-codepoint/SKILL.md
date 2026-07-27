---
name: feature-testcase-from-codepoint
version: "1.0.0"
description: "Use when the user wants executable feature testcases from a specific feature point and code path, with CSV and mindmap-friendly outputs."
argument-hint: "[System] [Module] [Page] [Feature description] + relative code paths (multiple allowed) + optional requirement docs/business knowledge"
user-invocable: true
deps:
   internal: []
   external:
      - name: python3
         check: "python3 --version"
         install_hint: "Install Python 3 via system package manager or python.org"
---

# Feature Testcase Generation (Code-Path Driven)

Use this skill when the user provides a feature description plus relative code paths, and wants high-quality testcases grounded in both code evidence and business knowledge.

## Goals

1. Read and understand the specified feature point, relative code paths, requirement artifacts, and business knowledge.
2. Produce executable, verifiable, and traceable functional testcases (main flow, branches, exceptions, boundaries, permissions).
3. Output in a unified CSV structure and append into a single master testcase file in the testcase directory.
4. Generate a structured process document that can be converted to a mind map, emphasizing sequence, preconditions, and positive/negative branches.
5. If business knowledge is missing, ask focused follow-up questions first, then persist confirmed knowledge into the knowledge base.

## Minimum Input

Required:
- System name
- Feature description
- At least one relative code path (for example `src/views/**`, `src/api/**`)

Optional:
- Module/page/sub-page
- Requirement docs (PRD, AC, API specs)
- User-provided feature knowledge/rule checklist
- Assignee / Priority / Test Repository Path / Test Plan Linked / DevOps Team

---

## Execution Flow

### Phase 1: Determine Output Format and Storage Location

1. Reuse existing testcase directory style when present:
   - Preferred: `testcase/`
   - If explicitly requested by user: `test case/`
2. If a master file `testcases.csv` already exists, reuse its column order and conventions, then append by feature blocks.
3. Default CSV column order:
   - `TCID`
   - `Test Summary`
   - `Action`
   - `Result`
   - `Linked Issues`
   - `Assignee`
   - `Priority`
   - `Test Repository Path`
   - `Test Plan Linked`
   - `DevOps Team`
4. Storage layout:
   - `<test-root>/`
   - Master CSV is always `testcases.csv`
   - Mindmap source file is always `testcases_mindmap.md`
5. Append rules:
   - Insert new feature blocks in `Feature ID`/`TCID` order in the same CSV
   - Do not split into multiple CSV files per feature point
6. Mindmap source file:
   - Use hierarchical Markdown outline so mindmap tools can import/convert it
   - Append by feature blocks and keep a single file

### Phase 2: Read Requirements and Code Evidence

1. Parse the feature description and extract: goal, actor, trigger action, preconditions, and expected outcomes.
2. Inspect specified code paths and locate:
   - page entry points, button actions, form validations, state transitions, API calls, error handling, permission checks.
3. If requirement docs/knowledge text are provided, build mapping:
   - requirement item -> code evidence -> testable points
4. Mark evidence-gaps as `pending confirmation`; never invent rules.

### Phase 3: Business Knowledge Linking and Gap Handling

1. Reuse `knowledgebase/` or user-specified knowledge files first.
2. If the following key information is missing, ask targeted questions:
   - role-permission boundaries
   - state transition rules
   - data definition/calculation rules
   - error message behavior and handling strategy
3. After user confirms, persist to:
   - `knowledgebase/<system>/<module>.md` (create directory if missing)
4. For updates to existing knowledge, list proposed changes and ask for confirmation before editing.

### Phase 4: Test Scenario Design (Full Coverage)

Cover these scenario types when applicable:

1. Main/normal flow
2. Branch flows
3. Exception flows (API failure, timeout, empty data, duplicate data)
4. Required field/format/length/boundary checks
5. Permission differences (visibility, operability, privilege escalation)
6. Data echo-back and persistence consistency
7. Page interactions and cross-page navigation
8. Import/export/download/print (if applicable)
9. Regression impact (upstream/downstream APIs and shared components)

While generating CSV testcases, also build the process mindmap view:

1. Expand main flow in chronological order
2. Add key preconditions before each step (use `No special preconditions` when none)
3. For each step, specify:
   - positive outcome
   - negative/exception branch
4. For state-transition features, include:
   - initial state
   - trigger action
   - intermediate state
   - terminal state
5. For permission scenarios, branch explicitly:
   - has permission
   - no permission
6. For validation scenarios, branch explicitly:
   - valid input
   - invalid/missing/over-length/malformed input

### Phase 5: Generate CSV Rows

1. One testcase equals one `TCID`; multiple rows under same `TCID` represent multiple steps.
2. Fill `Test Summary` only on the first row of each `TCID`; leave it empty on subsequent rows.
3. Fixed `Test Summary` format: `[Module]【Page】Feature Name`
4. If preconditions exist, include them in the first row `Action` cell together with the first action.
5. Whenever any field needs multi-line content, write real newline characters; never write literal `\n` or `\r\n`.
6. `Linked Issues` rule:
   - with issue ID: write the ID
   - without issue ID: `-`
7. Shared field precedence: user-specified > historical convention in same directory > default.
   - `Priority` default is `Medium`

### Phase 6: CSV Encoding and File Output Rules

1. CSV must be `UTF-8 with BOM`.
2. Line ending must be `CRLF` (Excel-friendly).
3. Fields containing comma/newline/double quote must use standard CSV escaping.
4. Multi-line `Action` (including preconditions) must stay within one cell and never shift columns.
5. After creating/updating any CSV, always run:
   - `.github/skills/feature-testcase-from-codepoint/normalize_csv_for_excel.py <target-csv-path>`
6. Post-write checks:
   - no garbled text
   - no column drift
   - newline fields do not break columns
   - cells show real line breaks, not literal `\n`
   - file starts with BOM bytes `EF BB BF`
   - file uses `CRLF`

### Phase 6.1: Mindmap Source File Rules

1. Besides CSV, always generate an additional `.md` mindmap source file.
2. Use hierarchical outline structure; recommended sections:
   - `# Feature Topic`
   - `## Entry/Role/Preconditions`
   - `## Positive Main Flow`
   - `### Step 1`
   - `#### Preconditions`
   - `#### Action`
   - `#### Positive Outcome`
   - `#### Negative/Exception`
   - `## Negative and Exception Flows`
   - `## Required/Length/Format Validation`
   - `## Permission Branches`
   - `## State Transitions`
3. Mindmap source must emphasize sequencing; do not only list disconnected test points.
4. Must clearly separate:
   - positive path
   - negative path
   - exception path
   - rollback path (if applicable)
5. The file must be importable/convertible by common mindmap tools via Markdown outline.

### Phase 7: Pre-Output Self-Check

1. Verify feature rules are mapped one by one into test scenarios.
2. Verify code evidence covers key paths (page/API/validation/exception).
3. Verify permission, boundary, exception, and interaction scenarios are not missing.
4. Verify `TCID` is continuous starting from `1`.
5. Under the same `TCID`, verify shared fields are consistent except `Test Summary`.
6. Verify CSV structure/encoding/newline format meets Excel open-directly requirements.
7. Verify Excel normalization script has run.
8. Verify mindmap source file is generated.
9. Verify mindmap includes preconditions, action order, positive outcomes, and negative outcomes.

---

## Output Template (Must Return After Execution)

1. Input summary: system, module, page, feature point, code paths, requirement sources
2. Coverage summary: main flow / exception / boundary / permission coverage
3. Business knowledge handling:
   - whether gaps existed
   - new/updated knowledge file paths (if any)
4. Testcase output:
   - full CSV file path
   - full mindmap source file path
   - whether directory is newly created or reused
   - file names
   - testcase count and `TCID` range
5. Uncovered risks and missing information

---

## Constraints

- Never fabricate business rules; if evidence is insufficient, mark `pending confirmation`.
- Prioritize minimal executable closed loop: produce runnable P0 first, then expand to P1/P2.
- Any file-writing action must write within workspace and clearly report testcase locations.
- Do not output UTF-8 CSV without BOM for Excel usage; BOM + CRLF normalization is mandatory.
- Do not generate CSV alone; CSV and mindmap source file must be produced together.
- Mindmap source must prioritize process understanding, not plain CSV duplication.

## Example Triggers

- "Use feature-testcase-from-codepoint and generate testcases for 'entry submission flow' based on `src/views/entries/index.vue` and `src/api/entries.js`, then output CSV."
- "Feature: entry save and print. Code: `src/views/entries/components/EntryDetailDialog.vue`. Combine my business knowledge and generate P0/P1 cases."
- "Based on popup features under `src/views/**/dialog`, generate actionable testcases in `[Module]【Page】Feature Name` format and write into testcase directory."
- "Use feature-testcase-from-codepoint. Besides CSV, also generate a mindmap-convertible Markdown process document highlighting preconditions, order, and positive/negative branches."
