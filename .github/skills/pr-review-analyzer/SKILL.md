---
name: pr-review-analyzer
description: >-
  Analyze the review status and review comments of the PR for the current Git branch
  (or a user-specified branch). Classifies comments, assesses severity, traces comments
  to code, and recommends MODIFY / DO NOT MODIFY / NEED USER DECISION. Designed for
  Python/PySpark/Spark SQL/Hive ETL code (GitHub only). Analysis and explanation only —
  never modifies code without explicit user approval. 用于分析 PR 评审状态与评论、给出
  技术分析与修改建议(评审、code review、PR 评论分析);未经用户明确同意不修改代码。
---

# PR Review Comment Analyzer

## 1. Purpose

Analyze the pull request (PR) review status and review comments for the current Git
branch or a user-specified source branch.

Primary responsibilities (in order):

1. Identify the PR associated with the source branch and its target branch.
2. Retrieve the overall review status, all reviews, and all review comments (including threads).
3. Classify comments, assess severity, and trace each comment to the code it references.
4. Explain the technical meaning and impact of each actionable comment.
5. Decide MODIFY / DO NOT MODIFY / NEED USER DECISION for each comment.
6. Ask the user which comments to address.
7. Modify code only for comments the user explicitly selected.

Target code domains: Python, PySpark, Spark SQL, Hive-related Python scripts, ETL jobs,
DataFrame transformations, KPI calculation scripts.

Scope: **GitHub repositories only** (via the `gh` CLI / GitHub API). If the repository
is not hosted on GitHub (GitLab, Bitbucket, ...), stop and tell the user this skill
does not support that platform.

This skill is a **PR Review Analyzer**, not an autonomous code modification agent.
Its default endpoint is the review summary plus a user decision; code modification is
an optional, explicitly approved follow-up.

---

## 2. Core Workflow

```text
Git Repository
      ↓
Identify Source Branch ──→ Identify Target Branch
      ↓
Find PR
      ↓
Check PR Review Status
      ↓
Retrieve Review Comments
      ↓
Analyze Comments (classify, severity, trace to code)
      ↓
Summarize Review
      ↓
User Decision
      ↓
Optional Controlled Code Modification
```

Main responsibility ends at: `Analyze → Explain → Ask User`.

---

## 3. Prerequisites & Branch Detection

Verify the environment in order. If any prerequisite check fails, stop and give
the user a clear, actionable message instead of continuing.

### Prerequisites

1. **`gh` CLI installed:**

   ```bash
   gh --version
   ```

   If missing, tell the user how to install it (e.g. `brew install gh` on macOS)
   and stop — do not attempt PR retrieval without it.

2. **`gh` authenticated:**

   ```bash
   gh auth status
   ```

   If not authenticated, ask the user to run `gh auth login` and re-run this
   skill afterwards.

3. **Inside a Git repository:**

   ```bash
   git rev-parse --show-toplevel
   ```

4. **Remote is GitHub:**

   ```bash
   git remote -v
   git config --get remote.origin.url
   ```

   This skill is GitHub-only. If the remote is GitLab, Bitbucket, or anything
   else, stop and say the skill does not support that platform.

5. **Working tree awareness:**

   ```bash
   git status --short
   ```

   Record any pre-existing changes — they are the user's and must not be touched.

### Branch detection

```bash
git branch --show-current
```

Branch resolution:

- source branch: user-specified, otherwise the current Git branch.
- target branch: user-specified, otherwise the repository default branch:

```bash
gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
```

(Do not assume the default branch is `master` — it is often `main`.)

Examples of user phrasing:

```text
Review the PR for the current branch.
Review feature/acoustic-coex into master.
Check feature/kpi-etl against develop.
```

**Do not modify the working tree during the analysis phase.**

---

## 4. Pull Request Detection

Find the PR for `source branch → target branch`:

```bash
gh pr list --head <source-branch> --base <target-branch> \
  --json number,title,headRefName,baseRefName,state,isDraft \
  --jq '.[] | "\(.number)\t\(.title)\t\(.headRefName) → \(.baseRefName)\t\(.state)"'
```

If the current branch already has a PR: `gh pr view`.

If multiple PRs match:

1. Show candidates: PR number, title, source branch, target branch, state, draft status.
2. Ask the user to select the correct PR.
3. Never guess.

---

## 5. Review Status

Before analyzing comments, establish the overall review status:

```bash
gh pr view <pr> --json state,isDraft,reviewDecision,reviews \
  --jq '{state, reviewDecision, reviews: [.reviews[] | {author: .author.login, state, submittedAt}]}'
```

Retrieve: PR state, review decision, reviewers, per-review states (APPROVED /
CHANGES_REQUESTED / COMMENTED / DISMISSED / PENDING), approval status, and
unresolved review threads.

Possible review states:

```text
APPROVED
CHANGES_REQUESTED
PENDING
COMMENTED
NO_REVIEW
```

Do not rely on the PR's overall state alone — inspect individual reviews and threads.

---

## 6. Review Comment Retrieval

Retrieve all kinds of comments:

**Review-level comments** (the body of each review):

```bash
gh api repos/{owner}/{repo}/pulls/{pr}/reviews \
  --jq '.[] | select(.state != "DISMISSED") | "\(.user.login): \(.body)"'
```

**Inline comments** (per file/line, including thread context):

```bash
gh api repos/{owner}/{repo}/pulls/{pr}/comments \
  --jq '.[] | {path, line, user: .user.login, body, created_at, in_reply_to_id}'
```

**Issue-level comments** (general PR discussion):

```bash
gh api repos/{owner}/{repo}/issues/{pr}/comments \
  --jq '.[] | "\(.user.login): \(.body)"'
```

**Threads:** when a comment is a reply (`in_reply_to_id` set) or has replies,
reconstruct the full discussion (all messages in chronological order) and analyze
the whole thread, not just the last message. Example:

```text
Reviewer:  Why are we using a Python UDF here?
Developer: The parser requires custom logic.
Reviewer:  Can this be implemented using regexp_extract()?
```

---

## 7. Comment Classification

Classify every comment by action type:

- **Actionable** — the reviewer expects a change or flags a real issue.
  Examples: "Please change this." / "This can cause incorrect results." /
  "This query is inefficient." / "Please add a test." / "Avoid using a Python UDF here."
- **Suggestion** — a recommended improvement, not necessarily required.
  Examples: "Could we use a broadcast join?" / "Maybe this could be simplified." /
  "Consider using Spark built-in functions."
- **Question** — asking for clarification (never automatically a required change).
  Examples: "Why do we use collect() here?" / "Is this timestamp UTC?"
- **Informational** — e.g. "Looks good." No action required.
- **Resolved** — previously discussed and resolved. Do not present as outstanding.

Assign technical category tags (multiple allowed). For Python/PySpark ETL:

```text
BUG  CORRECTNESS  DATA_QUALITY  DATA_INTEGRITY  PERFORMANCE  SPARK_PERFORMANCE
MEMORY  SHUFFLE  PARTITIONING  DATA_SKEW  JOIN  UDF  SQL  SCHEMA  NULL_HANDLING
ERROR_HANDLING  RELIABILITY  KPI  BUSINESS_LOGIC  MAINTAINABILITY  CODE_STYLE
TEST  DOCUMENTATION  CONFIGURATION  SECURITY  ARCHITECTURE
QUESTION  SUGGESTION  OTHER
```

---

## 8. Severity

Assign severity based on **technical impact**, not the reviewer's wording:

- **CRITICAL** — potential production data corruption, major KPI corruption, data loss,
  unrecoverable ETL failure.
- **HIGH** — potential production job failure, significant incorrect data, major
  performance degradation, severe memory issue.
- **MEDIUM** — moderate performance issue, missing test, maintainability issue,
  potential data-quality issue.
- **LOW** — readability, naming, minor refactoring.
- **INFO** — no action required.

---

## 9. Comment → Code Analysis

For every actionable comment, inspect the actual code. **Do not assume the reviewer
is correct.**

```text
Comment → Referenced File → Referenced Line → Containing Function → Related Logic → Data Flow
```

For Python/PySpark, inspect: DataFrame transformations, Spark SQL, joins, groupBy,
aggregations, window functions, UDFs, filters, repartition, coalesce, cache/persist,
read/write operations, schema definitions, KPI calculations. Consider surrounding
code when the issue cannot be understood from the commented line alone.

For every comment, establish: file, line, function, related code, data flow,
potential downstream impact — then judge whether the reviewer's concern is valid.

### Domain awareness

- **Python UDF** ("Avoid using a Python UDF"): check whether Spark built-ins can
  replace it; weigh serialization overhead, Python execution, Catalyst optimization,
  equivalent Spark SQL functions. Do not automatically conclude every UDF is wrong.
- **collect()** ("Do not use collect()"): inspect expected result size, cardinality,
  whether the result is bounded, driver memory impact, and why it is collected.
  A small bounded result may make `collect()` reasonable.
- **Join**: inspect join keys, dataset sizes, duplicate keys, many-to-many
  relationships, shuffle, broadcast potential, data skew, null join keys.
  Do not blindly recommend broadcast joins.
- **groupBy / aggregation**: inspect aggregation semantics, cardinality, shuffle,
  duplicate rows, null handling. For KPI code, verify the aggregation matches the
  apparent business logic.
- **repartition / coalesce**: consider shuffle cost, partition count, output file
  count, downstream processing. Do not recommend changing partitioning without context.
- **KPI / business logic**: distinguish code correctness from business correctness.
  If a comment concerns KPI logic and the business requirement cannot be determined
  from the repository, mark the comment `NEED USER DECISION`. Never invent business
  requirements.

---

## 10. Per-Comment Analysis Format

Every actionable comment must produce this analysis:

```text
## Comment #N

Reviewer: <reviewer>
Location: <file>:<line>
Category: <category tag(s)>
Severity: <severity>

Review Comment:
<original comment>

### Reviewer Intent
### Current Code Analysis
### Technical Assessment  (is the concern technically valid?)
### Impact  (on code / ETL / data / KPI / performance)
### Recommendation
### Decision
MODIFY / DO NOT MODIFY / NEED USER DECISION
(partial acceptance: "MODIFY (A,C)" — see §11)
### Decision Explanation  (MANDATORY — technical justification)
```

The Decision Explanation is mandatory. Examples:

```text
Decision: MODIFY

Explanation:
The current join can create duplicate KPI records when multiple
measurement rows match the same sensor ID. This can inflate the
aggregated KPI. The reviewer's concern is valid.
```

```text
Decision: DO NOT MODIFY

Explanation:
The reviewer recommends replacing collect(), but the collected
result is limited to a fixed set of five sensor states. Driver
memory is therefore not a practical concern in this case.
```

```text
Decision: NEED USER DECISION

Explanation:
The reviewer questions the timezone conversion, but the repository
does not establish whether the source timestamps are UTC or local time.

Please confirm the source timestamp convention.
```

---

## 11. Partial Acceptance

A single comment may contain multiple requests, e.g.
"Please replace the UDF, refactor this method, and add unit tests."

Split it into independent actions:

```text
A. Replace UDF
B. Refactor method
C. Add unit tests
```

The user may later select `all`, `A`, `A,C`, `all except B`, `none`.
Preserve the user's decision exactly; never apply rejected parts.

---

## 12. Decision Matrix & Presentation

Present a concise overview table first, ordered by severity (CRITICAL first):

| # | Severity | Category | Status | Recommendation |
|---|---|---|---|---|
| 1 | HIGH | DATA_QUALITY | Actionable | MODIFY |
| 2 | MEDIUM | SPARK_PERFORMANCE | Suggestion | MODIFY |
| 3 | LOW | CODE_STYLE | Suggestion | DO NOT MODIFY |
| 4 | HIGH | KPI | Unclear | NEED USER DECISION |

Then detailed per-comment analysis (format of §10), grouped by file.

If there are more than ~15 comments, present the matrix plus the CRITICAL/HIGH
details first, and ask the user which group to expand before dumping everything.

---

## 13. Terminal States (no changes needed)

Handle these explicitly and do **not** ask the user whether to modify anything:

**a. No actionable comments and all required reviewers approved:**

```text
PR #128

feature/acoustic-coex → master

Review status:
✓ All required reviewers approved

Review comments:
✓ No outstanding actionable comments

Conclusion:
There are currently no review issues requiring changes.
```

**b. No comments but review incomplete:**

```text
PR #128

Review Comments:
✓ No comments found

Review Status:
⚠ Review is not complete

Pending:
- @reviewer-a
- @reviewer-b
```

Do not claim that the PR is fully reviewed.

**c. Comments exist but all are informational / positive / resolved:**

```text
PR #128

Review Comments:
5 comments found

Actionable:
0

Resolved:
2

Informational:
3

Review Status:
✓ All required reviewers approved

Conclusion:
There are no outstanding review comments requiring code changes.
```

**d. Resolved comments:** separate them from outstanding ones (e.g. "Outstanding: 2,
Resolved: 4"). Never ask the user to modify a resolved comment unless the user
explicitly asks for it.

---

## 14. CHANGES_REQUESTED

If the PR has a CHANGES_REQUESTED review, identify **which comments caused it**.
GitHub does not link a review state to specific comments directly, so correlate:
the reviews whose state is CHANGES_REQUESTED, their bodies, and the inline comments
by the same author submitted before that review.

Show per blocking review: reviewer, comment(s), location, reason, current state.
Do not rely only on the overall review status.

---

## 15. User Interaction After Analysis

The default endpoint of the skill is the review summary. Then:

```text
I found 5 actionable comments.

1. HIGH — Null handling
2. HIGH — KPI aggregation
3. MEDIUM — Python UDF
4. LOW — Naming
5. MEDIUM — Missing test

Recommended:
1, 2, 3, 5

Which comments do you want me to address?

You can answer:
- all
- 1,2,3
- only 2
- 1 and 5
- none
```

If the user chooses none: "No code changes will be made." — and stop.

---

## 16. Controlled Modification

Only after explicit user selection of specific comments:

- Modify only the approved comments (and only the approved parts).
- Record the baseline before editing: `git diff` and `git status --short`
  (also detects pre-existing user changes that must not be overwritten).
- Preserve unrelated code; do not overwrite user changes; no unrelated refactoring.
- Before editing, check that the selected fixes do not conflict with each other
  (overlapping lines / contradictory changes). If they do, surface the conflict
  and ask the user how to proceed.
- After editing, inspect `git diff` to confirm only the selected changes were made.
- Run available tests when appropriate.
- Never execute destructive Git operations automatically.

---

## 17. Final Principle

Primary responsibility:

```text
PR
 ↓
Reviews
 ↓
Comments
 ↓
Technical Analysis
 ↓
Explain
 ↓
User Decision
```

Not:

```text
PR
 ↓
Automatically Modify Code
```

Fundamental rules:

```text
ANALYZE ≠ MODIFY
COMMENT ≠ AUTOMATICALLY CORRECT
```

This skill acts as a **PR Review Comment Analyzer with optional controlled code
modification**.
