---
name: test-code-generator
version: "1.0.0"
description: "Use when generating automated test code from designed test cases, including Playwright UI, Page Objects, Jest/supertest API tests, fixtures, and config."
metadata:
  tags:
    - development
    - code-generation
    - test-automation
deps:
  internal: []
  external:
    - name: playwright
      check: "npx playwright --version"
      install_hint: "npm init playwright@latest"
    - name: jest
      check: "npx jest --version"
      install_hint: "npm install --save-dev jest @types/jest ts-jest"
    - name: supertest
      check: "node -e \"require('supertest')\""
      install_hint: "npm install --save-dev supertest @types/supertest"
user-invocable: true
argument-hint: "[task description or technical specification]"
---

# Code Generation and Implementation

Automated test-code generation skill, mainly used by the test-automation-gen agent to produce test scripts and test configuration artifacts.

## When to Use

- Generate Playwright UI test scripts and Page Object Model code
- Generate Jest + supertest API test scripts
- Create test config files (`playwright.config.ts`, `jest.config.ts`, `tsconfig.json`)
- Implement test utility functions, fixtures, and test-data factories

## Prerequisites

Check target frameworks before code generation:

```bash
# Playwright
npx playwright --version || npm init playwright@latest

# Jest + TypeScript
npx jest --version || npm install --save-dev jest @types/jest ts-jest

# supertest
node -e "require('supertest')" || npm install --save-dev supertest @types/supertest
```

## Execution Phases

### Phase 1: Analyze Testcases

1. Read testcase CSV produced by `test-case-design`.
2. Identify testcases where `Automation Candidate: Yes`.
3. Group by `Test Type`: UI, API, Integration.
4. Select framework by type: Playwright for UI, Jest + supertest for API.

### Phase 2: Generate Page Object Model (UI)

Create a Page Object class for each target module:

```typescript
// pages/<Module>Page.ts
import { Page, Locator } from '@playwright/test';

export class <Module>Page {
  readonly page: Page;

  // Locators sorted by selector priority
  readonly createButton: Locator;   // data-testid > aria-label > id > CSS
  readonly titleInput: Locator;
  readonly submitButton: Locator;

  constructor(page: Page) {
    this.page = page;
    this.createButton = page.locator('[data-testid="<module>-create-btn"]');
    this.titleInput = page.locator('#<module>-title');
    this.submitButton = page.locator('button[type="submit"]');
  }

  // Page navigation
  async navigate(): Promise<void> {
    await this.page.goto('/<module>');
    await this.page.waitForLoadState('networkidle');
  }

  // User actions: one method per action
  async clickCreate(): Promise<void> {
    await this.createButton.click();
  }

  async fillTitle(title: string): Promise<void> {
    await this.titleInput.fill(title);
  }

  async submit(): Promise<void> {
    await this.submitButton.click();
  }
}
```

**Selector priority**: `data-testid` > `aria-label` > `id` > stable CSS class > text content > XPath

### Phase 3: Generate UI Test Scripts

Map CSV `Action`/`Result` patterns into Playwright operations:

| CSV Pattern | Playwright Code |
|----------|----------------|
| "Open <page>" | `await page.goto('<url>')` |
| "Click <element>" | `await locator.click()` |
| "Input <text>" | `await locator.fill('<text>')` |
| "Select <option>" | `await locator.selectOption('<value>')` |
| "Wait for <object>" | `await page.waitForSelector(...)` |
| "Shows <text>" | `await expect(locator).toBeVisible()` |
| "Contains <text>" | `await expect(locator).toContainText('<text>')` |
| "Navigate to <URL>" | `await expect(page).toHaveURL(/<pattern>/)` |

```typescript
// test_<feature>.spec.ts
import { test, expect } from '@playwright/test';
import { <Module>Page } from './pages/<Module>Page';

test.describe('<Feature Name>', () => {
  let modulePage: <Module>Page;

  test.beforeEach(async ({ page }) => {
    modulePage = new <Module>Page(page);
    await modulePage.navigate();
  });

  test('<TCID>: <Test Summary>', async ({ page }) => {
    // Step 1 - mapped from CSV Action column
    // Step 2 - mapped from CSV Action column
    // Assertion - mapped from CSV Result column
  });
});
```

### Phase 4: Generate API Test Scripts

```typescript
// test_<feature>.api.ts
import request from 'supertest';
import { describe, it, expect, beforeAll } from '@jest/globals';

const BASE_URL = process.env.BASE_URL || 'http://localhost:8080';
let authToken: string;

describe('<Feature Name> API', () => {
  beforeAll(async () => {
    // Precondition setup: fetch auth token if needed
  });

  it('<TCID>: <Test Summary>', async () => {
    const res = await request(BASE_URL)
      .<method>('<endpoint>')
      .set('Authorization', `Bearer ${authToken}`)
      .send(<request_body>);

    expect(res.status).toBe(<expected_status_code>);
    expect(res.body.<field>).toEqual(<expected_value>);
  });
});
```

### Phase 5: Generate Config Files

```typescript
// playwright.config.ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './playwright',
  timeout: 30000,
  retries: 1,
  use: {
    baseURL: process.env.BASE_URL || 'http://localhost:8080',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
});
```

### Phase 6: Generate Index

Write `automation/_index.json` to map each generated script to source TCIDs.

## Error Handling

| Scenario | Handling |
|------|---------|
| Framework not installed | Still generate code and add comment `// Requires: npx playwright install` |
| CSV step cannot be mapped | Add `// TODO: Manual step - <original CSV Action text>` |
| Selector not found in code | Add `// TODO: Verify selector - no code evidence` |
| API endpoint unknown | Add `// TODO: Verify endpoint - inferred from CSV Action` |

## Constraints

- **Do not execute tests** - generate code only. Execution belongs to `test-execution`.
- **Do not modify source implementation** - write only under `automation/`.
- **Page Object is mandatory** - no raw inline selectors in test files.
- **Keep TCID in test name** - every test function must include source TCID.
- **Enforce selector priority** - prefer `data-testid`; document fallback logic in comments.

## Output

All generated code is placed under `automation/`:

```text
automation/
  _index.json
  playwright/<module>/pages/<Module>Page.ts
  playwright/<module>/test_<feature>.spec.ts
  api/<module>/test_<feature>.api.ts
  config/playwright.config.ts
  config/jest.config.ts
  config/test.env
  package.json
```

## Example Triggers

- "Generate Playwright tests for TC-0001 through TC-0012"
- "Create API test scripts from test-cases/testcases.csv"
- "Build Page Objects for a target module based on src/views/<module>/"
