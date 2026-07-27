# Security Test v_0.1.0

`security-scan` is the registered skill ID for the `Security Test v_0.1.0` package.

It is packaged for phase1 only and checks three scenarios:

- TC-01 Swagger or OpenAPI exposure
- TC-02 Actuator exposure
- TC-03 inert reflected XSS candidate checks

## Unzip And Use

1. Keep the folder name as `security-scan`.
2. Place the folder under `.agents/skills/` in the workspace.
3. Keep the bundled `scripts/`, `references/`, and `docs/` subfolders unchanged.
4. Open the workspace and invoke the skill through the chat agent.

This package is self-contained. It does not require any external project folder to be present.

## Prerequisites

- A local workspace that supports `.agents/skills/`
- Python available on the local machine for the bundled scanner runtime
- An approved internal target URL in a non-production environment
- An `approval-id` for the scan request

## Recommended Prompt Style

Use natural-language prompts such as:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234.
```

For TC-03:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. Include inert XSS reflection checks and use safe-validation.
```

For browser-assisted TC-03 confirmation:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If browser-assisted mode is needed, use the TC-03 scaffold rows in browser-results-template.json, replace method and parameter with the concrete UI action you exercised, and record whether the inert marker is raw, escaped, or absent in DOM-visible output.
```

If the target is reachable in the browser but not from direct HTTP tooling:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If direct HTTP is blocked, use browser-assisted mode and keep the per-path probe records.
```

For TC-01 and TC-02 browser-assisted batch completion:

```text
Use security-scan to scan https://example.internal/app in staging with approval-id APPSEC-1234. If direct HTTP is blocked, use browser-assisted mode, fill browser-results-template.json for every TC-01 and TC-02 row, then finalize the run automatically.
```

## Package Limits

- Only TC-01 through TC-03 are available.
- It does not include TC-04 through TC-08.
- It does not perform destructive exploitation.
- It does not rely on active XSS payloads.
- It should not be used against production targets.

See `docs/usage.md` for behavior details and output artifacts.