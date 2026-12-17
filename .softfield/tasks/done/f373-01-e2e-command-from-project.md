---
id: f373-01-e2e-command-from-project
milestone: f373-a-new-project-s-setup-should
difficulty: 2
depends_on: []
files:
  - runner/config.py
  - runner/loop.py
  - runner/templates/project.toml
  - runner/instructions/bootstrap.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_config.py
agent: lead
area: factory
---

## Goal
A milestone review runs a project's end-to-end tests with the command the project names in `[checks] e2e_command`, so a project whose tests don't take pytest-playwright's `--browser` or an `e2e` marker no longer stops its review before a test runs.

## Context
- `.softfield/cards/f373-a-new-project-s-setup-should.md`, Decisions D1 to D4.
- `runner/loop.py`: `run_e2e` and `E2E_BROWSERS`, the line it builds today.
- `runner/config.py`: `Checks` and `project_checks`, how the other `[checks]` keys are read and defaulted.
- `runner/templates/project.toml`: the `[checks]` a new project starts from.
- `runner/instructions/bootstrap.md`, "Both" step 1: the checks a setup fills in.

## Done when
- `Checks.e2e_command` reads `[checks] e2e_command` (a list of strings); a missing key gives `("uv", "run", "pytest", "-q", "-m", "e2e", "--browser", "chromium", "--browser", "webkit")`, today's line; a value that isn't a list of strings is a `ConfigError`.
- `run_e2e` runs `e2e_command` followed by the `e2e` folders, and its output starts with the command it ran on one line; with no `e2e` folders it still passes with `NO_E2E` and runs nothing.
- `runner/templates/project.toml` writes `e2e_command = ["uv", "run", "pytest", "-q"]` under `e2e`, with a short comment saying a project adds its own flags (browsers, markers) when its tests take them.
- `runner/instructions/bootstrap.md` "Both" step 1 names `e2e_command` beside `e2e` in one short clause.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
