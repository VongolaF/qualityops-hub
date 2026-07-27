---
name: security-scan
version: "1.0.0"
description: "Use when scanning approved internal URLs for Swagger/OpenAPI exposure, Actuator exposure, and inert reflected XSS candidates (TC-01/02/03)."
metadata:
  tags:
    - security
    - api
    - scanning
deps:
  internal: []
  external: []
user-invocable: true
argument-hint: "[target URL] [scan mode quick-win|quick-win-with-xss] [browser-assisted mode]"
---

# Security Test v1.0.0

Registered skill ID: `security-scan`.

Use this skill when the user wants a small, local, unzip-ready scanning package for approved internal URLs.

This package is self-contained inside this skill folder. It does not depend on any external project folder at runtime.

## Scope

This skill only covers:

- TC-01 Swagger or OpenAPI exposure
- TC-02 Actuator exposure
- TC-03 inert reflected XSS candidate checks

Do not expose or run TC-04 through TC-08 from this package.

## What This Skill Means

Treat this package as a phase1 security validation skill, not a full penetration test tool.

- It is designed for first-pass screening of approved internal URLs.
- It is strongest at identifying exposed Swagger/OpenAPI and Actuator endpoints.
- It can surface reflected XSS candidates, but it does not prove exploitability.
- It keeps per-request evidence so a tester can review what was probed and what came back.

## Scenario Semantics

- TC-01 probes common Swagger/OpenAPI paths appended to the base URL. A finding is only promoted when the response looks like real Swagger or OpenAPI content, not because a path returned HTTP 200.
- TC-02 probes common Actuator paths appended to the base URL. A finding is only promoted when the response looks like a real management or Actuator endpoint.
- TC-03 uses inert reflection markers on query, form, and JSON-backed inputs. It looks for reflection signals and escaping behavior, but it does not send active exploit payloads and does not confirm script execution.

## How Test Engineers Should Read The Result

Read the artifacts in this order:

1. `normalized-findings.json`: the final normalized conclusion layer.
2. `probe-results.json`: the per-request evidence layer.
3. `case-summary.json`: the case coverage and pending or skipped status layer.
4. `review-summary.json`: the totals and warnings layer.

Use the `verdict` field as the main interpretation key:

- `confirmed`: used mainly for TC-01 and TC-02 when the endpoint exposure is supported by semantic evidence. This is close to an actionable confirmed exposure finding, subject to a normal evidence check.
- `candidate`: used mainly for TC-03 when reflected input suggests a possible XSS-relevant sink. Treat this as a risk lead that still needs manual validation.
- `control-observed`: used when reflection appears escaped or controlled. Treat this as an observed defensive signal, not a confirmed vulnerability and not a clean pass.

If a run has no findings, interpret it as no signal under the current paths, current rendering path, and current execution conditions. It is not proof that the target is free of these risks.

If a browser-assisted run still has pending entries, treat the run as incomplete until the browser results are filled and finalized.

## Invocation Model

Treat this as a URL-driven scanning skill. The colleague using it should not need to run local commands manually.

When using this skill:

1. Collect `target-url`, `environment`, `approval-id`, and `scan-mode`.
2. Default to profile `quick-win`.
3. Use profile `quick-win-with-xss` only when the user explicitly wants inert XSS reflection checks and the approved mode is `safe-validation`.
4. If direct HTTP access is blocked but a browser can reach the target, switch to the browser-assisted workflow.
5. Read `browser-results-template.json` from the run directory and batch-complete every TC-01 and TC-02 entry with browser observations.
6. For TC-01 and TC-02, capture `status`, `final_url`, `content_type`, and a short semantic `body_snippet`; leave `result` blank unless a manual override is required.
7. Call `finalize-browser` with the filled template and continue until TC-01 and TC-02 are no longer pending.
8. If TC-03 is selected, use the TC-03 scaffold rows in `browser-results-template.json`, replace `method` and `parameter` with the concrete query/form/json interaction you exercised, and record whether the inert marker is raw, escaped, or absent in DOM-visible output.
9. Return a concise summary plus the artifact directory that contains `request.json`, `probe-results.json`, `browser-results-template.json`, `normalized-findings.json`, and related run records.

## Deliberate Limits

- Only `TC-01`, `TC-02`, and `TC-03` are allowed.
- Only `quick-win` and `quick-win-with-xss` are allowed.
- `--static-target` and `--enable-upload-probes` are intentionally rejected.
- Production targets, destructive payloads, and active exploit payloads are out of scope.

See `README.md` for teammate setup and `docs/usage.md` for prompt-level usage examples.