# Inputs

Templates used by the standalone Performance Testing skill.

## Files

- run-config.txt: local env template for tool checks and run metadata
- api-interface-template.csv: API list template, open and edit in Excel
- test-requirements-template.md: template for test requirements and run policy
- scenarios.csv: optional scenario/round planning sheet

## How To Use

1. Copy and edit local config:
   cp inputs/run-config.txt inputs/run-config.local.txt
2. Fill API list in api-interface-template.csv using Excel.
3. Fill performance requirements in test-requirements-template.md.
4. Update performance-testing/Scripts/global-headers.env, especially AUTHORIZATION if the API requires login.
5. Run precheck before execution from the skill root:
   bash scripts/precheck.sh run

## Security Rules

- Never commit real token values.
- Never commit personal IDs, usernames, or private hostnames.
- Keep local absolute paths only in local files.
- The skill already bundles its Python runner and rebuild scripts, so PERF_RUNNER_SCRIPT and PERF_REBUILD_SCRIPT are advanced overrides only.
