# Analysis Rubric

Read this reference after retrieval is complete and before classifying discussions.

## 1. Independent dimensions

Classify each technical concern independently.

**Action type**

- `Actionable`: explicit change request or valid defect.
- `Suggestion`: optional improvement.
- `Question`: clarification request; not automatically a change.
- `Informational`: no action required.

**Resolution**

- `Unresolved`: GitHub thread is not resolved.
- `Resolved`: GitHub thread is resolved.
- `Not applicable`: review body or PR discussion has no thread state.

**Position**

- `Current`: current diff.
- `Outdated`: historical diff.
- `Not applicable`: no inline position.

Resolution and position are independent. An unresolved outdated concern may still
apply. A resolved concern normally requires no reviewer action, but resolution is
not proof of code correctness.

**Recommendation**

- `MODIFY`: valid and sufficiently specified change.
- `DO NOT MODIFY`: unjustified, already addressed, or harmful change.
- `NEED USER DECISION`: missing business rule, requirement, or material tradeoff.

**Confidence**

- `HIGH`: directly supported by code, tests, schema, plan, or explicit requirement.
- `MEDIUM`: well-supported with a named assumption.
- `LOW`: important context missing; normally pair with `NEED USER DECISION`.

## 2. Severity

- `CRITICAL`: likely production data corruption, major KPI corruption, data loss, or
  unrecoverable ETL failure.
- `HIGH`: likely production failure, significant incorrect data, major degradation,
  or severe memory issue.
- `MEDIUM`: moderate performance/data-quality risk, missing test, or maintainability
  issue.
- `LOW`: readability, naming, or minor refactor.
- `INFO`: no action required.

Severity reflects technical impact, not reviewer tone.

## 3. Categories

```text
BUG CORRECTNESS DATA_QUALITY DATA_INTEGRITY PERFORMANCE SPARK_PERFORMANCE
MEMORY SHUFFLE PARTITIONING DATA_SKEW JOIN UDF SQL SCHEMA NULL_HANDLING
ERROR_HANDLING RELIABILITY KPI BUSINESS_LOGIC MAINTAINABILITY CODE_STYLE
TEST DOCUMENTATION CONFIGURATION SECURITY ARCHITECTURE QUESTION SUGGESTION OTHER
```

## 4. Code tracing

For every concern, establish:

```text
source discussion
referenced file/location
merge-base code
commented commit code
PR-head code
containing function/query
upstream and downstream data flow
tests/schema/requirements
impact and evidence
```

Locations:

- multi-line: `<path>:<start>-<end>`;
- single-line: `<path>:<line>`;
- file-level: `<path> (file-level)`;
- review body/discussion: `PR-level`;
- deleted/outdated: historical location with original OID and diff hunk;
- unavailable: `Location unavailable`.

Never invent a line or requirement.

## 5. Resolved high-risk exception

Resolved comments are separated from outstanding reviewer work. However, if current
PR-head code independently demonstrates a `CRITICAL` or `HIGH` defect:

1. do not reopen or modify the resolved thread without authorization;
2. report a separate **Current code risk** linked to the resolved source;
3. explain why the risk remains despite resolution;
4. recommend `MODIFY` or `NEED USER DECISION` based on evidence;
5. require normal user approval before code changes.

This exception is for verified code risk, not disagreement with a reviewer.

## 6. PySpark and ETL checks

**Python UDF**

Check built-in equivalence, serialization cost, Python worker execution, Catalyst
optimization, null semantics, and behavior parity. A UDF is not automatically wrong.

**collect()**

Check cardinality bounds, driver memory, data growth, call frequency, and why local
materialization is needed. A small fixed set may be reasonable.

**Join**

Check keys, uniqueness, null keys, many-to-many multiplication, data sizes, shuffle,
skew, broadcast feasibility, and KPI duplication. Do not recommend broadcast without
size evidence.

**Aggregation/window**

Check grouping cardinality, duplicate rows, null handling, window partition/order,
aggregation semantics, and KPI denominator/numerator consistency.

**Partitioning/cache**

Check shuffle cost, partition count, file size/count, reuse, eviction, unpersist,
downstream layout, and skew.

**Schema/time**

Check coercion, precision, timezone/source convention, evolution, missing columns,
nullability, and ANSI-mode behavior.

**KPI/business logic**

Separate technical correctness from business correctness. If repository evidence
does not establish the rule, use `NEED USER DECISION`.

## 7. Evidence standard

Do not assume the reviewer is correct. Prefer, in order:

1. executable test or reproducible example;
2. explicit schema/requirement/configuration;
3. code and data-flow proof;
4. Spark plan or bounded size/cardinality evidence;
5. documented repository convention;
6. clearly labeled assumption.

Each recommendation must cite its evidence and confidence. Do not output a
success-shaped recommendation when relevant code or diff retrieval is incomplete.
