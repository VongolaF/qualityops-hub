# Writeback Policy

This policy applies to all Jira, Xray, and Confluence write operations performed by project agents and skills.

## Scope

Covered operations:

- Creating or updating Jira issues, including Test, Test Execution, Bug, Story, and comments
- Linking Jira/Xray issues, tests, plans, executions, and defects
- Importing or updating Xray test results
- Creating, updating, previewing, or publishing Confluence pages
- Uploading evidence, screenshots, reports, or attachments to Jira/Xray/Confluence

Read-only discovery, local artifact generation, and local report rendering do not require writeback confirmation.

## Required Gates

Before any remote write, the agent must show a concise confirmation summary and wait for explicit user approval unless a calling contract explicitly sets a non-interactive write mode.

The summary must include:

- Target system: Jira, Xray, or Confluence
- Operation type: create, update, link, import, upload, preview, or publish
- Target project, space, issue key, execution key, plan key, or page id when known
- Number of affected items
- Source artifact path used as the canonical input
- Whether the operation can create duplicate assets

## Discovery Before Retry

If a create, import, or publish request fails with timeout, HTTP 5xx, partial success, or an ambiguous response, do not retry blindly.

First run discovery by stable identifiers such as:

- Jira issue summary + issue type + project
- Xray Test/Test Execution key, test run scope, or imported result identity
- Confluence title + parent page + space

Prefer adopting and completing a partially created asset over creating a duplicate.

## Post-Write Verification

After every remote write, the agent must read back the remote state and record the result in the local sync log.

Verification should confirm:

- Created or updated asset exists
- Required links are visible from the expected side
- Xray result status counts match the local execution summary
- Defect links are visible on the expected Test Execution or Test Run
- Confluence preview or publish page has the expected title, parent, and latest version

If the write succeeds but verification fails, report the result as `partial` and preserve the local artifact path for recovery.

## Evidence And Secrets

- Never write PATs, passwords, session cookies, bearer tokens, or raw security findings into local artifacts or remote issue bodies.
- Security evidence must be sanitized before attaching to Jira/Xray/Confluence.
- Raw evidence may remain in a local review path only when the user explicitly approves that retention.

## Canonical Sources

- Testcase publishing must use the reviewed testcase artifacts, not regenerated requirements.
- Test result writeback must use execution result artifacts, not inferred status.
- Report publishing must use rendered report artifacts and must not reuse historical sprint numbers.