---
name: contract-test
version: "1.0.0"
description: "Use when generating Pact consumer expectations, verifying provider contracts, or managing consumer-driven contract test files for frontend-backend API consistency."
deps:
  internal: []
  external:
    - name: pact-js
      check: "node -e \"require('@pact-foundation/pact')\""
      install_hint: "npm install --save-dev @pact-foundation/pact @pact-foundation/pact-node"
    - name: jest
      check: "npx jest --version"
      install_hint: "npm install --save-dev jest"
user-invocable: true
argument-hint: "[consumer name/provider name] [Pact file path] [Pact Broker URL]"
---

# Contract Testing (Pact)

Consumer-driven contract testing ensures frontend (consumer) and backend (provider) API contracts remain consistent.

## Overview

```text
Consumer (frontend)                    Provider (backend)
    │                                       │
    ├─ Define expected API behavior         │
    │  GET /users/1 -> {id, name}           │
    │                                       │
    ├── pact.json -> Pact Broker ->         │
    │                                       ├─ Verify provider satisfies contract
    │                                       │  GET /users/1 returns {id, name}
    │                                       └── Publish verification result -> Pact Broker
```

## When to Use

- Frontend/backend separation where API contract stability must be guaranteed
- API dependency verification across microservices
- Breaking-change checks during version upgrades
- Multi-team collaboration where ungoverned API changes must be prevented

## Quick Reference

### Consumer Side - Generate Pact Contract

```typescript
import { Pact } from '@pact-foundation/pact';
import path from 'path';

const provider = new Pact({
  consumer: 'frontend-app',
  provider: 'user-service',
  port: 1234,
  dir: path.resolve(process.cwd(), 'pacts'),
});

describe('User service contract', () => {
  beforeAll(() => provider.setup());
  afterAll(() => provider.finalize());

  it('gets user details', async () => {
    await provider.addInteraction({
      state: 'user with ID=1 exists',
      uponReceiving: 'a request for user details',
      withRequest: {
        method: 'GET',
        path: '/users/1',
        headers: { Accept: 'application/json' },
      },
      willRespondWith: {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: {
          id: 1,
          name: 'Test User',
          email: 'test@test.com',
        },
      },
    });

    const res = await fetch('http://localhost:1234/users/1', {
      headers: { Accept: 'application/json' },
    });
    const user = await res.json();

    expect(res.status).toBe(200);
    expect(user.id).toBe(1);
    expect(user.name).toBeDefined();
  });

  it('returns 404 for non-existing user', async () => {
    await provider.addInteraction({
      state: 'user ID=999 does not exist',
      uponReceiving: 'request for non-existing user',
      withRequest: { method: 'GET', path: '/users/999' },
      willRespondWith: { status: 404 },
    });

    const res = await fetch('http://localhost:1234/users/999');
    expect(res.status).toBe(404);
  });
});
```

### Provider Side - Verify Pact Contract

```typescript
import path from 'path';
import { Verifier } from '@pact-foundation/pact';

describe('Pact provider verification', () => {
  it('verifies all consumer contracts', async () => {
    const output = await new Verifier({
      providerBaseUrl: 'http://localhost:8080',
      pactUrls: [path.resolve(__dirname, '../pacts/frontend-app-user-service.json')],
    }).verifyProvider();

    expect(output).toBeTruthy();
  });
});
```

### Publish to Pact Broker

```bash
# Publish pact files
npx pact-broker publish ./pacts \
  --consumer-app-version=1.0.0 \
  --broker-base-url=https://pact-broker.example.com \
  --broker-token=$PACT_BROKER_TOKEN

# Check deploy safety
npx pact-broker can-i-deploy \
  --pacticipant=frontend-app \
  --version=1.0.0 \
  --broker-base-url=https://pact-broker.example.com
```

## Error Handling

| Scenario | Handling |
|------|---------|
| pact-js not installed | Show install command and continue workflow |
| Pact Broker unavailable | Use local pact files and skip publish |
| Provider verification failed | Report concrete diff and mark Failed |
| Mock server port conflict | Auto-select available port |

## Output

```text
pacts/
  frontend-app-user-service.json
```

## Integration Points

This skill is invoked by:
- `test-automation-gen` - Phase 4 Pact consumer test generation
- `test-execution` - Phase 3 provider-side Pact verification
