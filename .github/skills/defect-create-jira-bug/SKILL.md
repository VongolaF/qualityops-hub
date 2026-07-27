---
name: defect-create-jira-bug
version: "1.0.0"
user-invocable: true
description: "Use when creating a structured Jira Bug from a service-specific template, including project, component, labels, assignee, priority, reporter, and description fields."
argument-hint: "Free-form description of the bug to file, e.g. 'Wrong object orientation for car ID 27727 at BDC 6015837 in job b98859a0'"
metadata:
  tags:
    - defect-management
    - jira
    - bug-creation
deps:
  internal: []
  external:
    - name: jira-cli
      check: "jira version"
      install_hint: "brew install ankitpokhrel/jira-cli/jira-cli"
---

# Create Jira Bug

Create a new Jira Bug for a specific service using the description template and field rules provided by the calling agent.

**Read the calling agent's service context** to obtain all service-specific values: Jira project key, description template, expected component, required labels, default assignee, and field exceptions.

---

## Execution Steps

## Boundary with jira-quick-bug

- `defect-create-jira-bug`: structured creation when caller already provides project/template/component/labels/assignee/field rules.
- `jira-quick-bug`: fast capture for ad-hoc user-reported issues without full service template context.
- If mandatory service-context fields are missing and cannot be inferred, do not guess templates; ask user or switch to `jira-quick-bug`.

### Step 1 - Collect Inputs from Agent Context

Read the following from the calling agent's service context:

| Input | Source |
|---|---|
| **Jira project** | Agent service context (`jira-project`) |
| **Description template** | Agent service context (`bug-description-template`) |
| **Component** | Agent service context (`required-component`) |
| **Required labels** | Agent service context (`required-labels`) |
| **Default assignee** | Agent service context (`default-assignee`) |
| **Priority** | Caller argument or agent default; use `Medium` if unspecified |
| **Reporter** | Current user if determinable; otherwise blank |

If any mandatory input is missing and cannot be inferred, ask user before continuing.

---

### Step 2 - Fill Description Template

Populate the description template with values from user input and known context.

Possible placeholders:

```text
*platform:* <value>
*preconditions:* <value>
*SW-Version:* <value>
*expected result:* <value>
*observed result:* <value>
*error-time:* <value>
*possible impact:* <value>
*trace link:* <value>
```

Rules:
- Fill each placeholder with concrete known values.
- If unknown, leave value blank instead of guessing.
- Do not remove placeholder labels.
- Preserve original template structure (wiki list, table, or free-form prose).

---

### Step 3 - Build Ticket Payload

| Field | Value |
|---|---|
| **Issue type** | Bug |
| **Project** | From agent context |
| **Summary** | One-line concise summary from user input |
| **Description** | Filled template from Step 2 |
| **Component/s** | From agent context; honor project-specific exceptions |
| **Labels** | All required labels from agent context |
| **Affects Version/s** | From user or context; empty if unknown |
| **Assignee** | Default assignee from agent context |
| **Priority** | From argument or default (`Medium`) |
| **Reporter** | Current user if determinable |

---

### Step 4 - Confirm and Create Ticket

Before creating, always show summary and **wait for explicit confirmation**:

```text
Ready to create Bug ticket in <project>:
  Summary:          <summary>
  Component:        <component>
  Labels:           <labels>
  Affects Version:  <version or empty>
  Assignee:         <assignee>
  Priority:         <priority>
  Description:      [see above]

Shall I create this ticket?
```

Proceed only after user confirmation.
Exception: if caller sets `confirm-before-create: false` in service context, create immediately.

After creation:
- return ticket key and direct link
- summarize filled fields and blank fields

---

## Quality Checklist

- [ ] Agent context fully read before filling template
- [ ] Template structure preserved; no placeholder labels removed
- [ ] Component exceptions respected
- [ ] Required labels preserved
- [ ] Affects Version left blank rather than guessed when unknown
- [ ] Ticket key and URL returned after creation
