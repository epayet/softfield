---
id: f366-01-refactor-tickets-skip-fail-on-main
milestone: f366-let-a-ticket-the-planner-marks
agent: lead
area: factory
difficulty: 3
depends_on: []
files:
  - runner/tasks.py
  - runner/gates.py
  - runner/instructions/task-format.md
  - runner/instructions/task-writing.md
  - runner/instructions/rules.md
  - docs/workflow.md
  - tests/runner/test_tasks.py
  - tests/runner/test_gates.py
tests:
  - tests/runner/test_tasks.py
  - tests/runner/test_gates.py
---

### Goal
A ticket marked `refactor: true` passes the `tests-fail-on-main` gate, since its tests keep main's behaviour, as ADR 61 decides.

### Context
- `.softfield/adr/61-a-refactor-ticket-keeps-main-s-behaviour.md`: items 1–5, and item 9's refactor half. **Build only once its status is Accepted.** Items 6–8 (content paths) are f366-02's.
- `.softfield/cards/f366-let-a-ticket-the-planner-marks.md`: "What happened" and Decisions D1–D3.
- `runner/tasks.py`: `Task` and `parse_task` read `tests_only`; read `refactor` the same way. `preflight` holds `TESTS_ONLY`; add D3's problem beside it (an existing `tests:` file means one present in the repo).
- `runner/gates.py`, `gate_tests_fail_on_main`: its `tests_only` branch is the example for the refactor skip (D2).
- `runner/instructions/task-format.md`: document the field beside `tests_only` (frontmatter block and a short "Refactor tickets" section): ADR 61 items 2, 4 and 5's Done when standing line.
- `runner/instructions/task-writing.md`: one bullet on when the lead marks a ticket a refactor (ADR 61 items 1, 2 and 5).
- `runner/instructions/rules.md`: items 6 and 7 gain ADR 61 item 9's refactor sentences.
- `docs/workflow.md`: gate 13's line names the refactor skip beside `tests_only`.
- Tests: follow the `tests_only` cases in `tests/runner/test_gates.py` and `tests/runner/test_tasks.py`.

### Done when
- a ticket with `refactor: true` parses with `refactor` set; `refactor: "yes"` fails to parse, as `tests_only` does
- `gate_tests_fail_on_main` passes a refactor ticket whose changed tests pass on main, with D2's message
- a ticket without the field whose changed tests pass on main still fails the gate
- `preflight` reports D3's problem for a refactor ticket none of whose `tests:` exist, and nothing for one with an existing test file
- the four instruction files say what ADR 61 items 1, 2, 4, 5 and 9's refactor half say
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
