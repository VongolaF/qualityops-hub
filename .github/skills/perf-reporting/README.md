# Performance Testing

This is a sanitized, standalone skill package for API performance testing.

## Included

- Bundled Python runner scripts
- JMeter shell wrappers
- Editable API and requirement templates
- Placeholder report workspace

## Sensitive Data Policy

- No personal token is bundled
- No local absolute path is prefilled in local-only config files
- Input templates use generic example URLs

## Quick Start

1. Open this folder as the working directory.
2. Copy local config:
   cp inputs/run-config.txt inputs/run-config.local.txt
3. Update performance-testing/Scripts/global-headers.env if authentication is required.
4. Run:
   bash scripts/init_perf_workspace.sh
   bash scripts/precheck.sh run
   bash scripts/run_performance.sh