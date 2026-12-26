---
id: f453-01-one-commit-per-ticket
milestone: f453-the-factory-seems-to-make-a
agent: lead
difficulty: 4
depends_on: []
files:
  - runner/gitops.py
  - runner/developer_job.py
  - runner/lead_job.py
  - runner/messages.py
  - docs/workflow.md
tests:
  - tests/runner/test_gitops.py
  - tests/runner/test_messages.py
  - tests/runner/test_loop.py
---

## Goal
A merged ticket is one commit on main: its code, and the ticket moved to `done/` with its result footer.

## Context
Read D1 and D2 in `.softfield/cards/f453-the-factory-seems-to-make-a.md`.
- Three places squash-merge a ticket, then move it, add its footer and commit again: `_merge` in `runner/developer_job.py`, `_settle_lead_task` and `_finish_branch` in `runner/lead_job.py`. In each, the move and the footer go into the merge's own commit. How `squash_merge` in `runner/gitops.py` lets them in is yours to choose; the three use the same way.
- `done_message` in `runner/messages.py` goes, with its tests. The merge's subject, body and trailers don't change: reviews and `softfield commits` read them.
- `commit_size` in `runner/gitops.py` gives `lines_changed` (`record_ticket` in `runner/session.py`), and the savings are counted from it. The ticket's own move and footer count nothing in it; other files under `.softfield/` count as today.
- `_is_runner_commit` in `runner/milestone.py` stays as it is: old history has these commits.
- `docs/workflow.md`, "Who made each commit": the bookkeeping row loses "task moves", and the line on a ticket's merge says it holds the ticket's move too.
- `tests/runner/test_loop.py` is over its size limit: change the assertions that look for the old commit in place, and put new tests in `tests/runner/test_gitops.py`.

## Done when
- after a developer's ticket merges, main has one new commit for it, holding the code and the ticket in `.softfield/tasks/done/` with its footer; the ticket is no longer in `.softfield/tasks/ready/` and the tree is clean
- the same holds for a lead ticket, and for a branch the lead finished after an escalation (from `.softfield/tasks/escalated/`)
- no commit reads `runner: <ticket> done, …`
- the commit kept for the ticket in the metrics database is that one, and its lines changed are what they were before this change
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
