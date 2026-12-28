---
id: f470-01-built-plan-sends-nothing
milestone: f470-actually-i-don-t-need-to
difficulty: 2
depends_on: []
files:
  - runner/approvals.py
  - runner/notify.py
  - runner/planner_job.py
  - .softfield/adr/57-plant-and-build.md
tests:
  - tests/runner/test_approvals.py
  - tests/runner/test_notify.py
  - tests/runner/test_planner_job.py
agent: lead
---

## Goal
A plan the owner planted to build is approved without a notification; one whose approval is refused, and so waits for the owner, sends one.

## Context
- Read D1–D3 in `.softfield/cards/f470-actually-i-don-t-need-to.md`.
- `def _built` in `runner/approvals.py` handles both the approval and the refusal, for `build`, `build-first` and `with-note`. The refusal opens a desk item and returns before anything is sent.
- `def run_planner` in `runner/planner_job.py` returns without a notification once it has added the approval request; its comment there says the approval's notification tells the owner, which is no longer so for a plan planted to build.
- `def item_message` in `runner/notify.py` already gives a desk item's words and page.
- `test_a_build_approvals_failed_notification_is_part_of_its_result` in `tests/runner/test_notify.py` relies on the ping that goes: move it to an approval with a note, and cover the refusal's failed send too.

## Done when
- Approving a `build` or `build-first` plan sends nothing. The thread's runner line, the request's result and the empty desk are as today.
- A refused `build`, `build-first` or `with-note` approval sends one notification, "The lead answered you", opening the card's thread. The desk item's text is as today, and main is unchanged.
- Approving a `with-note` plan still sends "The plan you approved with a note is queued", opening the thread.
- A notification that couldn't be sent is still added to the request's result, on a refusal too.
- `notify.BUILT` and the `noted` argument of `built_message` are gone, and no docstring or comment in `runner/` still says a plan approved on its own notifies.
- ADR 57 item 4 has a line under it: "**Amended by the owner, 2026-12-27 (F470):** an approval on its own sends no notification; a refused one does." Its other words stay.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
