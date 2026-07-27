# Lifecycle

## Stages

1. `Initialize`: check Jira/Confluence availability, read preferences, lock mode
2. `Resolve Inputs`: resolve sprint, template source, project, preview target, publish target
3. `Load Source`: load user template or built-in template and canonical rules
4. `Collect Data`: query sprint-scoped story, test, and defect data
5. `Render Report`: generate HTML or storage content and run consistency checks
6. `Preview`: create or update the preview page when enabled
7. `Publish`: publish formally only after explicit confirmation
8. `Persist Preferences`: write reusable defaults only when the user asks

## Mode Differences

- `user-template`: template source comes from Confluence
- `built-in-template`: template source is `references/Template.html` and data rules are `references/data-inquire-logic.md`

All other stage names and gate semantics stay the same.
