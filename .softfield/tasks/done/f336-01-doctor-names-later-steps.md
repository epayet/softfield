---
id: f336-01-doctor-names-later-steps
milestone: f336-when-a-project-is-set-up
difficulty: 3
depends_on: []
files:
  - runner/setup.py
tests:
  - tests/runner/test_setup.py
agent: lead
area: factory
---

## Goal
`softfield doctor` names the set-up steps a project with pages should have and lacks (`[shots]`, `[run]`), from one list the runner will reuse, without ever holding a project back for them.

## Context
- `.softfield/cards/f336-when-a-project-is-set-up.md`, Decisions D1 and D2: the list's shape and the wording.
- `runner/setup.py`: `doctor`, `Finding` (its `needed` field) and `_phone_finding`, the worked example of a finding that is only said.
- `runner/config.py`: `project_shots` reads `[shots]`; a `ConfigError` from it counts as "not set up", with its message.
- `runner/instructions/bootstrap.md`, "Both" steps 4 and 5: the steps each entry points at.

## Done when
- `LATER_STEPS` in `runner/setup.py` holds `shots` (ADR 40) and `run` (ADR 48 item 7), each with its ADR, its check on a folder, a plain line for the owner and its bootstrap step.
- `doctor` ends (before the phone's finding) with one `needed=False` finding per step: passed when it is set up, else saying what is missing and which bootstrap step does it.
- A project with neither still passes `setup.passes` and `setup.join`; a broken `[shots]` is a failed finding with the config error's words, not a crash.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
