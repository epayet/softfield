---
id: f465-01-review-tests-on-workers
milestone: f465-let-a-review-run-the-tests
agent: lead
difficulty: 2
depends_on: []
commands: [rm]
files:
  - runner/prompts.py
  - .softfield/tasks/ready/bug-06-review-suite-fits-one-call.md
tests:
  - tests/runner/test_prompts.py
---

### Goal
The test command in a review's brief runs on the project's workers, so a review sees the whole suite finish in one command.

### Context
Read "Decisions" in `.softfield/cards/f465-let-a-review-run-the-tests.md`. `def check_line` in `runner/prompts.py` writes the command; `def worker_args` in `runner/config.py` gives the workers' arguments, and `def gate_task_tests` in `runner/gates.py` shows the order: the `test` command, the workers, then the tests.
- `runner/**` is protected: write the test first, beside `def test_a_prompts_test_line_is_the_projects_command_then_the_tests` in `tests/runner/test_prompts.py`.
- `bug-06-review-suite-fits-one-call` asks for the same change: remove its file from `.softfield/tasks/ready/` with `rm`. Touch no other ticket.

### Done when
- with `test_workers = 16`, the command is the project's `test` command, then `-n 16`, then the tests: the suite's folders for a review, the ticket's tests for an escalation
- with `test_workers = 0`, it is as today
- `bug-06-review-suite-fits-one-call` is no longer in `.softfield/tasks/ready/`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
