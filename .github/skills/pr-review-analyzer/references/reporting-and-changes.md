# Reporting and Controlled Changes

Read this reference before presenting results or modifying code.

## 1. Overview

Order concerns by severity, then stable item number:

| # | Severity | Category | Type | Resolution | Position | Confidence | Recommendation |
|---|---|---|---|---|---|---|---|
| 1 | HIGH | DATA_QUALITY | Actionable | Unresolved | Current | HIGH | MODIFY |

For more than 15 concerns, show the matrix and CRITICAL/HIGH details first. Expand
other groups on request. Do not request approval for an item before showing its
detailed analysis.

## 2. Detailed concern format

```text
## Comment #N

Reviewer/Initiator: <Display Name> (@<login>)
Participants:
- <Display Name> (@<login>) - replied
Source: Inline thread / Review body / PR discussion / Current code risk
Location:
Resolution:
Diff Position:
Comment/thread IDs:
Links:
Category:
Severity:
Confidence:

Original comment:

Actions:
A. ...
B. ...

Reviewer Intent:
Current Code Analysis:
Technical Assessment:
Impact:
Recommendation:
Decision: MODIFY / DO NOT MODIFY / NEED USER DECISION
Decision Explanation:
Evidence:
```

Keep original comments unchanged. Split independent actions and preserve stable
action IDs such as `3A`, `3B`.

Use the public GitHub profile name when available, but always include `@login`.
For example:

```text
Reviewer/Initiator: <RNM7RT profile name> (@RNM7RT)
Participants:
- <XND2KOR profile name> (@XND2KOR) - replied
```

Do not put a reply author in the `Reviewer/Initiator` field unless they authored the
root review/comment. If no public name exists, show only `@RNM7RT` or `@XND2KOR`.

## 3. Review-state presentation

Show:

- PR identity and lifecycle;
- aggregate `reviewDecision`;
- current requested users/teams;
- reviewer/initiator and reply participants with optional public display names;
- effective/uncertain individual review history;
- outstanding, resolved, outdated, and informational counts;
- retrieval completeness;
- blocking `CHANGES_REQUESTED` reviews.

Link inline comments to a review by exact review ID. Only use author/time correlation
when an ID is unavailable, and label it inferred.

Never claim "all required reviewers approved" unless policy data supports it. Prefer
the exact statement `reviewDecision: APPROVED`.

## 4. Terminal states

Use a success terminal state only when retrieval and relevant code analysis are
complete.

- No actionable concerns + `reviewDecision: APPROVED`: no review issue requires a
  change.
- No comments + review incomplete: report no comments, pending requests/decision,
  and do not claim review completion.
- Only informational/resolved concerns: report their counts and any separate
  verified current-code risks.
- Incomplete source: display `ANALYSIS INCOMPLETE`, missing sources, and conclusions
  that cannot safely be made.

## 5. User selection

After analysis, ask which actions to address.

- `all` means all displayed, outstanding actions recommended `MODIFY`.
- It excludes `DO NOT MODIFY`, unresolved `NEED USER DECISION`, resolved threads,
  and undisclosed details.
- A separately reported **Current code risk** is not treated as a resolved-thread
  action. If displayed, outstanding, and recommended `MODIFY`, it is eligible for
  `all` through its own stable action ID.
- Selecting `NEED USER DECISION` does not supply the missing requirement. Ask the
  specific question, update the assessment, then obtain modification approval.
- If a user explicitly selects `DO NOT MODIFY`, explain the conflict and confirm.
- `none` means no code changes.

Preserve selections by stable action ID and GitHub source IDs, not table position
alone.

## 6. Pre-change refresh and authorization

Code changes require explicit action selection. Before editing:

1. refresh PR state, head/base OIDs, selected comments/threads, replies, resolution,
   body, `updatedAt`, and related review state;
2. compare with the analysis snapshot;
3. if meaning, code, or lifecycle changed, re-analyze and obtain fresh approval;
4. verify the current workspace matches the selected PR/follow-up branch;
5. reject local modification for an unrelated checkout;
6. record staged, unstaged, and untracked baseline:

```text
git status --short --untracked-files=all
git diff --binary
git diff --cached --binary
```

Code-change approval does not authorize commit, push, PR reply, review submission,
review dismissal, or thread resolution. Each requires separate authorization.

## 7. Controlled implementation

- Modify only selected actions and necessary supporting code.
- Preserve pre-existing work and unrelated files.
- Detect overlapping or contradictory fixes before editing; ask the user if needed.
- Do not invent business rules.
- Use the smallest complete fix consistent with repository conventions.
- Never use destructive Git operations.

## 8. Acceptance verification

Validation is not complete merely because tests pass. For each selected action:

1. compare post-edit changes against the recorded baseline;
2. rerun the smallest relevant test/lint/build command already present;
3. reproduce or reason through the original reviewer concern against the new code;
4. confirm the concern is eliminated without violating rejected sub-actions;
5. report `completed`, `partially completed`, `blocked`, or `failed`;
6. do not claim completion when behavior remains unverified or validation fails.

If the fix needs supporting changes, identify them explicitly.

## 9. Sensitive operational data

Keep analysis snapshots in session state, not committed files. Store identifiers and
hashes instead of full raw bodies when possible. Never print tokens, authorization
headers, private URLs containing credentials, or unrelated repository content.
Remove temporary raw API/diff artifacts when the task ends.
