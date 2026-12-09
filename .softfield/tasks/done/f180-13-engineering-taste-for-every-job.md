---
id: f180-13-engineering-taste-for-every-job
milestone: f180-how-does-one-mould-their-taste
difficulty: 3
depends_on: [f180-11-preferences-apart-from-craft]
agent: lead
files:
  - runner/prompts.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
Every job the factory starts reads the owner's engineering taste: their own `~/.config/softfield/engineering.md`, else the shipped default. That includes Claude's jobs, a terminal lead session and the local developers.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` item 1 and `.softfield/cards/f180-how-does-one-mould-their-taste.md` D13. Write the tests first: `runner/` is protected.
- In `runner/prompts.py`: `brief` builds a Claude job's system prompt, `lead_session` a terminal lead's, and `developer_instructions` the developers' file list. `_authors` already picks the machine's file over the package's. Follow how they handle `OWNER_DOC`.
- In a brief, the engineering file comes right after owner.md. For developers, it comes after the package's rules.md and developer.md, and before the project's `.softfield/project.md`, so a project's own rules win.
- The default is f180-11's runner/instructions/author/engineering.md. A missing file is skipped, as owner.md is.

### Done when
- a brief for every role in `SECTIONS` holds the engineering text, right after owner.md
- with a machine engineering.md, its text is used and the package's isn't
- `developer_instructions` lists the engineering file after the package's two and before the project's
- `lead_session` holds it too
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
