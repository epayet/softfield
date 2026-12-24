---
id: f330-01-fix-tickets-on-tests-are-tests-only
milestone: f330-when-a-pre-review-finding-only
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
  - runner/review_job.py
  - tests/runner/test_review_job.py
tests:
  - tests/runner/test_review_job.py
---

### Goal
A checkpoint fix ticket whose `files:` are all under `tests/` says `tests_only: true`, whatever kind the finding had, so it passes pre-flight and goes to a developer instead of escalating.

### Context
- `.softfield/cards/f330-when-a-pre-review-finding-only.md`: "What happened" and Decisions D1–D3.
- `runner/review_job.py`, `fix_ticket`: today `tests_only` comes from `first.kind == "test"` alone. Decide it once `files` is known (including the fallback to the ticket at fault's files), and use it for the id's `-tests`, the frontmatter and the wording.
- `runner/tasks.py`, `preflight` and `TESTS_ONLY`: the rule the fix ticket must pass.
- `.softfield/tasks/done/f317-03-fix-test-app-uses-open.md`: the ticket this would have written differently (kind `code`, one finding in `tests/factory_dashboard/test_app.py`, at fault `f317-02`, itself `tests_only`).
- `tests/runner/test_review_job.py`: follow `test_a_fix_ticket_from_a_read_only_finding_stays_a_developer_ticket_in_the_repo`, which ends with `preflight(task, repo) == []`.

### Done when
- a `code`-kind finding whose file is under `tests/` gives a developer ticket with `tests_only: true`, an id ending in `-tests`, D2's neutral wording, and `preflight` returns no problem
- a finding whose file isn't in the repo, on a ticket at fault whose files are only tests, gives a `tests_only` ticket too
- a `code`-kind finding on a file outside `tests/` gives the same ticket as today
- a `test`-kind finding gives the same ticket as today
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
