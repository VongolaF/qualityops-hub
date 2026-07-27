---
name: db-access
version: "1.0.0"
description: "Use when initializing/updating DB access configuration or querying configured databases, including controlled read/write operations by project/environment."
metadata:
  tags:
    - database
    - setup
    - sql
    - postgresql
deps:
  internal: []
  external:
    - name: psycopg2
      check: "python3 -c 'import psycopg2'"
      install_hint: "pip install psycopg2-binary"
    - name: PyYAML
      check: "python3 -c 'import yaml'"
      install_hint: "pip install pyyaml"
user-invocable: true
argument-hint: "[mode: setup|query|schema|write] [project] [environment] [SQL query]"
---

# Database Access (Unified Skill)

This skill handles the full database access lifecycle in one place:

- Initialize or update shared DB configuration
- Verify local Python runtime and DB driver availability
- Run queries, inspect schema, and execute controlled write operations

## When to Use

- First-time database access setup
- Adding or updating project/environment connection settings
- Querying data from a configured project/environment
- Inspecting database/table/column structure
- Asking Copilot to compose SQL and run it
- Performing controlled write operations

## Modes

- `setup`: initialize or update `.github/config/db-access/connections.yaml`
- `query`: execute read-only SQL queries
- `schema`: inspect database/table/column structure
- `write`: execute write SQL or DDL (explicit confirmation required)

## Execution Steps

### 1. Fixed Configuration File

Always read:

- `.github/config/db-access/connections.yaml`

If the config file is missing or invalid:

- In `setup` mode: create or repair the config
- In all other modes: stop and ask the user to run `mode=setup` first

### 2. Setup Mode (Initialize/Update)

Run only when `mode=setup`:

1. Confirm DB type, project name, environment name, and intended scope
2. Validate three local prerequisites:
   - Python is available
   - Dependencies can be installed
   - Driver import works
3. Prepare dependencies:
   - `psycopg[binary]`
   - `PyYAML`
4. Create or update config entries:
   - default project and default environment
   - project/environment mappings
   - connection details, profile definitions, `operationRouting`
5. Enforce permission constraints:
   - at least one `readonly` profile must exist
   - production defaults to `readonly` only
6. Validate config integrity:
   - default project/environment exist
   - referenced profiles exist
   - `operationRouting` points to valid profiles
   - credentials resolve via `passwordEnv` or `password`

### 3. query/schema/write Modes (Runtime Access)

Run only when `mode=query|schema|write`.

#### 3.1 Resolve Project and Environment

Resolve target by this order:

1. Explicit user-provided project and environment
2. Config defaults
3. Ask user only if still ambiguous

#### 3.2 Resolve Profile and Preflight Checks

Resolve `operationRouting` by task type:

- `read`
- `write`
- `ddl`

Then verify:

- Python runtime is available
- required DB driver is available
- target profile exists
- username resolves correctly
- `passwordEnv` or `password` exists

#### 3.3 Read Operations Execute Directly

For read-only tasks, execute query/schema/sql-explain directly and include source project/environment in output.

#### 3.4 Write and DDL Require Explicit Confirmation

For write/DDL tasks:

- Reject immediately if no matching profile exists
- Print a confirmation summary and wait for explicit user confirmation
- Summary must include: project, environment, host, port, database, schema, profile, DB user, and SQL operation type

## Behavioral Constraints

- Maintain only `.github/config/db-access/connections.yaml`
- Prefer fixed config over fuzzy context inference
- Read-only by default
- Never proactively expose plaintext passwords or secrets
- Treat DB account permissions as a real security boundary
- Explicitly call out unsafe permission models

## Usage Note

- Use `db-access (mode=setup)` for initial setup or preflight validation.

## Output Format

Whenever possible, report:

- source project
- source environment
- database type
- active profile
- read-only vs write operation class
- execution result summary
- if failed: exact failure point and suggested fix

## Example Prompts

- Initialize DB access with `db-access (mode=setup)`
- Add `projectA` `dev` environment and validate `operationRouting`
- Query table data in `projectA` `test`
- Inspect table schema in `projectB` `prod`
- Query this table using the configured environment
- Execute a read-only SQL statement
- Update one row in `dev`
