# Artifact Contracts

These contracts define the stable handoff artifacts used by the QA agent pipeline. Agent documents may include examples, but these fields are the canonical interface between stages.

## Lifecycle Status Semantics

Shared status semantics across stage artifacts:

| Status | Meaning | Operator Expectation |
|------|------|-------|
| `completed` | Stage finished successfully with no blocking gaps | Can continue to the documented next stage |
| `partial` | Stage produced usable output with warnings or degraded fallback | User should review warnings before writeback/publish |
| `blocked` | Stage cannot continue without human or environment intervention | Follow `nextAction` to repair missing input, dependency, or data |

Rules:

- `blocked` must not use forward-progress `nextAction` values such as `ready-for-preview` or `ready-for-publish`.
- `partial` may continue only when the downstream contract explicitly allows degraded input.
- `completed` should only be used when required canonical artifacts are present and readable.

## Run State: `artifacts/<run-id>/_run.json`

Required top-level fields:

| Field | Type | Notes |
|------|------|-------|
| `runId` | string | Stable run identifier |
| `status` | string | `pending`, `in_progress`, `completed`, `partial`, `failed`, `blocked`, or `aborted` |
| `stage` | string | One of the stage values in `.github/copilot-instructions.md` |
| `nextAction` | string | Next suggested action, kebab-case or `none` |
| `createdAt` | string | ISO8601 timestamp |
| `config` | object | Resolved input config |
| `pipeline` | object | `from`, `to`, and `skippedAgents` |
| `agents` | object | Per-agent status, output path, error, and metrics |
| `loop` | object | Required when loop mode is enabled; see Loop State Contract |

Loop object (when present):

| Field | Type | Notes |
|------|------|-------|
| `enabled` | boolean | Whether loop execution is enabled |
| `iteration` | number | Current loop iteration, starts from 0 |
| `budget` | number | Maximum allowed loop iterations |
| `status` | string | `idle`, `running`, `stopped`, or `budget_exhausted` |
| `stopReason` | string | Deterministic stop reason or `none` |
| `objectiveSnapshot` | object | Current closure metrics for stop-rule evaluation |

## Loop State: `artifacts/<run-id>/loop/_state.json`

Required fields when loop mode is enabled:

| Field | Type | Notes |
|------|------|-------|
| `generatedAt` | string | ISO8601 timestamp |
| `enabled` | boolean | Loop mode flag |
| `iteration` | number | Current iteration |
| `budget` | number | Maximum iterations |
| `remainingBudget` | number | `budget - iteration` |
| `entryStage` | string | Usually `execution-finished` |
| `nextStage` | string | Usually `test-failure-analysis` or `completed` |
| `stopRule` | object | Active deterministic stop conditions |
| `decision` | object | Continue/stop decision with evidence |
| `objective` | object | Current values such as retest pass rate and unresolved failed TCIDs |

`decision` should include:

```json
{
  "action": "continue" ,
  "reason": "failed-tcids-remain",
  "triggeredBy": ["failedTcids > 0", "remainingBudget > 0"]
}
```

## Requirement Features: `requirements/_feature_list.json`

Required structure:

| Field | Type | Notes |
|------|------|-------|
| `meta.analyzedAt` | string | ISO8601 timestamp |
| `meta.sources` | array | Source identifiers or paths |
| `meta.featureCount` | number | Count must match `features.length` |
| `features[].id` | string | Stable `F-001` style id |
| `features[].name` | string | Feature name |
| `features[].priority` | string | `P0`, `P1`, `P2`, or mapped equivalent |
| `features[].acceptanceCriteria` | array | AC ids or statements |
| `features[].businessRules` | array | Rule ids or statements |
| `features[].sourceRefs` | array | Must not be empty for sourced requirements |

## Testcase Index: `test-cases/_index.csv`

Required columns, in order:

```csv
TCID,Feature ID,Test Summary,Priority,Test Type,test_classification,Automation Candidate,Linked Requirement,Linked Jira Issue,CSV File Path
```

Rules:

- `TCID` must be unique and stable after first publication.
- `test_classification` must be one of `Functional Suitability`, `Performance Efficiency`, or `Security Test`.
- `CSV File Path` must point to the canonical testcase CSV (`test-cases/testcases.csv`).
- `Linked Requirement` must match the relevant `Requirement ID` in feature CSV rows.

## Consolidated Testcase CSV: `test-cases/testcases.csv`

Required columns:

```csv
TCID,Test Summary,Action,Result,Linked Issues,Assignee,Priority,Test Repository Path,Test Plan Linked,DevOps Team,Requirement ID,Test Type,Automation Candidate
```

Rules:

- Consecutive rows with the same `TCID` form one scenario.
- Rows should be ordered and grouped by Feature ID / Requirement ID so a single CSV can represent all functional points without splitting into multiple files.
- `Action` and `Result` must be concrete and verifiable.
- Excel-facing CSV files must use UTF-8 with BOM and CRLF line endings.

## Feature Testcase CSV

Compatibility heading used by validator scripts. The canonical file is still `test-cases/testcases.csv`.

```csv
TCID,Test Summary,Action,Result,Linked Issues,Assignee,Priority,Test Repository Path,Test Plan Linked,DevOps Team,Requirement ID,Test Type,Automation Candidate
```

## Execution Result CSV

Required columns:

```csv
TCID,Test Summary,Status,Priority,Actual Result,Evidence,Defect ID,Executed At,Notes
```

Rules:

- `Status` must be `Passed`, `Failed`, `Blocked`, or `Not Run`.
- `Passed` requires real execution evidence.
- `Failed` requires an actual result and evidence reference.
- Data scenarios must not be marked `Passed` without required UI/database reconciliation.

## Performance Summary: `execution/perf-summary.json`

Required fields:

| Field | Type | Notes |
|------|------|-------|
| `passed` | number | Count of passed performance scenarios |
| `failed` | number | Count of failed performance scenarios |
| `errorRate` | string | Error rate percentage string |
| `throughput` | string | Requests per second summary |
| `avgResponseTime` | string | Average response time summary |
| `p95ResponseTime` | string | P95 response time summary |
| `p99ResponseTime` | string | P99 response time summary |

Rules:

- Produced by `performance-test` when performance scenarios are executed.
- Canonical location is `artifacts/<run-id>/execution/perf-summary.json`.
- Companion HTML report, when present, should be written to `artifacts/<run-id>/execution/perf-report.html`.

## Security Summary: `execution/security-summary.json`

Required fields:

| Field | Type | Notes |
|------|------|-------|
| `confirmed` | number | Count of confirmed findings |
| `candidate` | number | Count of candidate findings |
| `controlObserved` | number | Count of defensive signals observed |
| `blocked` | number | Count of blocked security cases if any |
| `warnings` | array | Non-blocking caveats and coverage limits |

Rules:

- Produced by `security-test` when security scenarios are executed.
- Canonical location is `artifacts/<run-id>/execution/security-summary.json`.
- Must not contain raw exploit payloads or unsanitized writeback content.

## Traceability Matrix: `traceability/_matrix.csv`

Required columns, in order:

```csv
Source Ref,Feature ID,AC ID,Risk ID,TCID,Test Type,Automation Script,Execution Status,Evidence,Defect ID,Report Section
```

Rules:

- `Feature ID` must match `features[].id` in `requirements/_feature_list.json` unless the row represents an orphan testcase detected by validation.
- `TCID` must match `test-cases/_index.csv` when present.
- A requirement feature with no linked testcase must still appear as a matrix row with blank `TCID` and `Execution Status=Not Covered`.
- `Automation Script` is populated from `automation/_index.json` when a script is mapped to the TCID.
- `Execution Status` is populated from execution result CSV files and must use `Passed`, `Failed`, `Blocked`, `Not Run`, `Not Covered`, or `Orphan Test Case`.
- `Passed` rows must include `Evidence`.
- `Defect ID` is populated from execution results or `defects/_index.json` when a failed TCID is linked to a defect.

## Traceability Coverage: `traceability/_coverage.json`

Required top-level fields:

| Field | Type | Notes |
|------|------|-------|
| `generatedAt` | string | ISO8601 timestamp |
| `totals.featuresTotal` | number | Total requirements features |
| `totals.featuresCovered` | number | Features with at least one linked TCID |
| `totals.testCasesTotal` | number | Total rows in `test-cases/_index.csv` |
| `totals.testCasesWithExecution` | number | Testcases with execution status other than `Not Run` |
| `totals.evidenceRequired` | number | Passed rows that require evidence |
| `totals.evidencePresent` | number | Passed rows with evidence |
| `coverage.featureCoveragePercent` | number | Deterministic percentage, 0-100 |
| `coverage.testExecutionCoveragePercent` | number | Deterministic percentage, 0-100 |
| `coverage.evidenceCoveragePercent` | number | Deterministic percentage, 0-100 |
| `gaps.uncoveredFeatures` | array | Feature IDs with no linked TCID |
| `gaps.orphanTestCases` | array | TCIDs linked to missing feature IDs |
| `gaps.passedWithoutEvidence` | array | Passed TCIDs missing evidence |
| `gaps.failedWithoutDefect` | array | Failed TCIDs without linked defect; warning unless strict mode requires defects |

## Traceability Audit Manifest: `traceability/_audit_manifest.json`

Required fields:

| Field | Type | Notes |
|------|------|-------|
| `generatedAt` | string | ISO8601 timestamp |
| `status` | string | `ready`, `partial`, or `blocked` |
| `matrixPath` | string | Usually `traceability/_matrix.csv` |
| `coveragePath` | string | Usually `traceability/_coverage.json` |
| `blockingIssueCount` | number | Count of deterministic traceability blockers |
| `warnings` | array | Non-blocking traceability warnings |

Rules:

- `status=ready` requires no uncovered features, no orphan testcases, and no passed TCIDs without evidence.
- `status=partial` means the matrix was built but at least one deterministic blocker or warning exists.
- `status=blocked` is reserved for missing or unreadable canonical input artifacts.
- Report generation and writeback gates should read this manifest before publishing final results.

## Report Manifest: `reports/_manifest.json`

Required fields:

| Field | Type | Notes |
|------|------|-------|
| `status` | string | `success`, `partial`, or `blocked` |
| `mode` | string | `user-template` or `built-in-template` |
| `resolved_inputs` | object | Sprint, project, template, language |
| `artifacts` | object | Local report paths and optional page ids |
| `metrics` | object | KPI, test summary, and defect summary where available |
| `loop_metrics` | object | Optional loop closure metrics when loop mode is enabled |
| `data_sources` | object | Jira, Xray, Confluence source list |
| `warnings` | array | Fallbacks and missing-data notes |
| `consistency_check.passed` | boolean | Must be explicit |
| `traceability` | object | Matrix, coverage, and audit status references when traceability artifacts exist |
| `next_action` | string | One of the report lifecycle next actions |

`traceability` should include:

```json
{
  "matrixPath": "traceability/_matrix.csv",
  "coveragePath": "traceability/_coverage.json",
  "auditManifestPath": "traceability/_audit_manifest.json",
  "auditStatus": "ready"
}
```

`loop_metrics` should include when loop mode is enabled:

```json
{
  "loopCount": 2,
  "loopBudget": 3,
  "retestPassRate": 0.8,
  "failedTcidsBefore": 5,
  "failedTcidsAfter": 1,
  "budgetExhausted": false,
  "stopReason": "all-failed-tcids-closed"
}
```