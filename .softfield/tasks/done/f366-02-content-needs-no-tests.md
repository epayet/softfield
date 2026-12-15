---
id: f366-02-content-needs-no-tests
milestone: f366-let-a-ticket-the-planner-marks
agent: lead
area: factory
difficulty: 4
depends_on: [f366-01-refactor-tickets-skip-fail-on-main]
files:
  - runner/config.py
  - runner/tasks.py
  - runner/gates.py
  - runner/instructions/task-format.md
  - runner/instructions/task-writing.md
  - runner/instructions/rules.md
  - docs/workflow.md
  - tests/runner/test_config.py
  - tests/runner/test_tasks.py
  - tests/runner/test_gates.py
tests:
  - tests/runner/test_config.py
  - tests/runner/test_tasks.py
  - tests/runner/test_gates.py
---

### Goal
A project can list its content paths, and a ticket that changes only those may have no `tests:`, as ADR 61 items 6–8 decide.

### Context
- `.softfield/adr/61-a-refactor-ticket-keeps-main-s-behaviour.md`: items 6–9. **Build only once its status is Accepted.**
- `.softfield/cards/f366-let-a-ticket-the-planner-marks.md`: Decisions D3–D6.
- `runner/config.py`, `Checks` and `project_checks`: add `content` the way `dependency_dirs` is read (D4).
- `runner/tasks.py`: `parse_task` makes `tests:` required and non-empty through `_str_tuple`; let it be empty, and add D3's second problem to `preflight` beside `TESTS_ONLY`, matching `files:` against the project's content globs with `matches_any` from `runner/gates.py`.
- `runner/gates.py`, `gate_task_tests`: D5's check when the ticket has no `tests:`; follow the `tests_only` branch of `gate_tests_fail_on_main` for the shape of the failure.
- `runner/instructions/task-format.md`: `content` and a short "Content tickets" section beside f366-01's "Refactor tickets"; `runner/instructions/task-writing.md`: when the lead writes `tests: []` (items 7–8); `runner/instructions/rules.md` item 6: item 9's "no `tests:`" sentence; `docs/workflow.md`: the `task-tests` gate's line.
- Tests: follow the `tests_only` cases in `tests/runner/test_gates.py` and `tests/runner/test_tasks.py`, and the `[checks]` cases in `tests/runner/test_config.py`.

### Done when
- a project.toml with `content = ["site/**/*.css"]` in `[checks]` gives `Checks.content` that tuple; with none, it is empty
- a ticket with `tests: []` parses
- `preflight` refuses `tests: []` when a `files:` path matches no content glob, or the project has none, and accepts it when all match
- `gate_task_tests` passes a no-tests ticket whose branch changed only content paths and `ALWAYS_ALLOWED` files, and fails, naming them, one that changed another file
- a ticket with `tests:` runs `gate_task_tests` as today
- the four instruction files say what ADR 61 items 6–9 say
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
