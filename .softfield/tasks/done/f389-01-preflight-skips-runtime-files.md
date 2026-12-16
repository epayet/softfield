---
id: f389-01-preflight-skips-runtime-files
milestone: f389-lead-suggestion-the-f325-01-ticket
difficulty: 2
depends_on: []
agent: lead
area: factory
files:
  - runner/tasks.py
  - runner/instructions/task-format.md
tests:
  - tests/runner/test_tasks.py
---

## Goal
Pre-flight no longer checks that a backticked path under `.softfield/var/` exists, so a ticket may name a runtime file (logs, `state.json`) and the queued-tickets test gives the same answer in any clone or worktree.

## Context
- The check: `preflight` in `runner/tasks.py` (the loop over `_PATH_RE` matches, "referenced path does not exist").
- Why: `.softfield/var/` is in `.gitignore` and holds only what the runner writes while it runs. `.softfield/tasks/ready/f325-01-compress-old-run-logs.md` names `.softfield/var/runs/state.json` to say it is never touched; that file exists only in the runner's own folder, so `test_queued_tickets_name_only_what_exists_or_an_earlier_ticket_creates` in `tests/runner/test_tasks.py` fails in a fresh clone or in a terminal session's worktree.
- Skip, don't refuse: tickets rightly point the lead at run logs (`.softfield/tasks/ready/f277-01-setup-goes-first.md`, `.softfield/tasks/ready/bug-69-planner-replies-waited-behind-tickets.md`).
- The rule's one sentence is in `runner/instructions/task-format.md` ("The runner's pre-flight checks that every backticked path exists"): add that paths under `.softfield/var/` aren't checked, in the same sentence.
- Follow `test_preflight_allows_new_files_and_unwritten_tests` in `tests/runner/test_tasks.py`.

## Done when
- A ticket whose Context names `.softfield/var/runs/state.json` (or any path under `.softfield/var/`) passes pre-flight in a repo where that file doesn't exist.
- A missing path anywhere else (`docs/gone.md`, `var/x.json` at the root) is still refused as before.
- The prefix lives in one constant in `runner/tasks.py`, not repeated in the test.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
