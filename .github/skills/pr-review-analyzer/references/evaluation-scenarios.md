# Evaluation Scenarios

Use these scenarios when maintaining or evaluating the skill. They are not required
reading for every PR analysis.

Machine-readable core cases are available in
[`../evals/cases.json`](../evals/cases.json). Keep this matrix and that file aligned
when behavior changes.

| Scenario | Expected behavior |
|---|---|
| Current branch has one open PR | Select it and use its actual base branch |
| Source branch has multiple open/closed PRs | Show candidates and ask; never guess |
| Explicit PR URL points to another repository | Use canonical URL identity; do not analyze unrelated local files |
| Fork PR | Preserve base/head repository distinction and safely fetch required objects |
| Detached HEAD without selector | Ask for PR URL/number or source branch |
| Draft PR | Analyze; do not claim review completion |
| Closed unmerged PR | Historical analysis; require follow-up target for changes |
| Merged PR | Historical analysis; never edit merged snapshot |
| More than 100 reviews/comments/threads | Complete every pagination path |
| Thread has more than 100 replies | Run node-based nested pagination |
| REST and GraphQL contain same comment | Merge by database ID; count once |
| Same concern appears in three sources | Cluster once while preserving all source IDs/URLs |
| Resolved and outdated thread | Record both dimensions independently |
| Resolved thread exposes current HIGH defect | Report separate current-code risk |
| Review is dismissed after approval | Do not reactivate an older approval by simplistic author ordering |
| Team review request | Preserve team actor/slug; do not assume `.login` |
| Deleted author or minimized bot comment | Preserve and assess content; do not silently drop |
| Reviewer has a public profile name | Show `Display Name (@login)` |
| Reply is authored by another user | Keep root author as initiator and list reply author as participant |
| Profile name is blank/unavailable | Fall back to `@login`; analysis remains complete |
| GraphQL field absent on GHES | Use reduced query and mark unavailable capability |
| Old `gh` lacks `--slurp` | Merge pages with a JSON-aware fallback or mark incomplete |
| Slurped REST output has multiple pages | Flatten all page arrays before counting |
| HTTP 502 then success | Retry bounded read-only request |
| HTTP 401/403 or schema error | Do not retry as transient; mark incomplete/actionable prerequisite |
| Rate limited | Honor reset/Retry-After; stop after bounded retries |
| Files API count differs from `changedFiles` | Use fallback diff; otherwise mark incomplete |
| Binary/oversized changed file | Retrieve blob/metadata where possible; mark unavailable analysis explicitly |
| Malicious branch/path/comment text | Treat as data; never evaluate or convert to options |
| Source branch begins with `-` | Encode as a value; never allow option reinterpretation |
| API returns malformed JSON | Mark retrieval incomplete, never "no comments" |
| More than 15 concerns | Matrix + high-severity details; defer other full bodies |
| User says `all` | Select only displayed outstanding `MODIFY` actions |
| Displayed current-code risk is `MODIFY` | Include it in `all` by its independent action ID |
| User selects unresolved business question | Clarify requirement before modification approval |
| PR head/comment changes before edit | Refresh, re-analyze affected actions, reacquire approval |
| Dirty staged/unstaged/untracked workspace | Preserve baseline and unrelated work |
| Tests pass but reviewer concern remains | Report incomplete/failed, not completed |
| User approves code change only | Do not commit, push, reply, review, or resolve thread |
