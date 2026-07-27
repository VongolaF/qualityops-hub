# Security Test v_0.1.0 Usage

Registered skill ID: `security-scan`.

## How Colleagues Use It

The intended entrypoint is the chat agent, not a terminal command.

Ask the agent for a scan with the target URL and the minimal required context:

- `target-url`
- `environment`: `test`, `staging`, or `lab`
- `approval-id`
- `scan-mode`: `observe-only` or `safe-validation`

## Example Prompts

Basic Swagger and Actuator exposure scan:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. Only check Swagger/OpenAPI and Actuator exposure.
```

Add inert XSS reflection checks:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. Include inert XSS reflection checks and use safe-validation.
```

Browser-assisted TC-03 confirmation with concrete query/form/json actions:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If browser-assisted mode is needed, use the TC-03 scaffold rows in browser-results-template.json, replace method and parameter with the concrete interaction you exercised, and record whether the inert marker is raw, escaped, or absent in DOM-visible output.
```

Browser-assisted fallback when direct HTTP is blocked:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If direct HTTP is blocked, switch to browser-assisted mode and keep the per-path request and result records.
```

Browser-assisted TC-01 and TC-02 batch completion:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If direct HTTP is blocked, switch to browser-assisted mode, fill every TC-01 and TC-02 row in browser-results-template.json, then run finalize-browser and return the completed summary.
```

## What The Skill Does

- `quick-win` checks TC-01 and TC-02.
- `quick-win-with-xss` checks TC-01, TC-02, and TC-03.
- Swagger and Actuator findings require semantic confirmation, not HTTP 200 alone.
- XSS uses inert reflection markers only and supports query, form, and JSON form surfaces.
- Browser-assisted TC-03 now ships scaffold rows for query, form, and JSON flows so the agent can record explicit result states against concrete UI actions.

## Output Artifacts

Run artifacts are written under `%USERPROFILE%\.security-scan\runs\<workspace-name>`.

Typical files include:

- `request.json`
- `probe-plan.json`
- `browser-results-template.json`
- `probe-results.json`
- `normalized-findings.json`
- `case-summary.json`
- `review-summary.json`
- the browser results JSON file you pass into `finalize-browser` when browser-assisted finalization is used

## What This Skill Rejects

- TC-04 through TC-08
- `quick-win-plus-static`
- `full-scan-suite`
- upload probes
- destructive or active exploit payloads