---
id: f279-14-folds-stay-as-you-left-them
milestone: f279-i-would-like-to-be-able
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/queue.html
tests:
  - tests/factory_dashboard/test_queue.py
---

### Goal
On `/queue`, a fold the owner closes stays closed, and one they open stays open, across every refresh on the page, and the page never jumps by itself.

### Context
Read the script at the end of `factory_dashboard/templates/queue.html`.
- It notes the open folds on `htmx:beforeSwap` only for the `#queue-live` swap, but opens them again on every `htmx:afterSettle`, including the top bar's 5 s `/live` poll in `factory_dashboard/templates/base.html` (`#live-poll`). A fold closed after the last 30 s refresh opens again every 5 s, and each reopening pushes the page down: the owner's "keeps reopening itself and scrolling at random places".
- Keep the set of open folds as the owner leaves them: update it on each fold's `toggle` event (it doesn't bubble: listen in the capture phase on `document`), and restore it only after the `#queue-live` swap (`event.detail.target`, or the element swapped in). The script adds behaviour only, inside a function.
- Follow the browser tests in `tests/factory_dashboard/test_queue.py`.

### Done when
- open a waiting group, close it, let the top bar's poll run twice: it stays closed
- open a ticket row, let the page's 30 s refresh run: it is still open, and the page's scroll position hasn't moved
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: tests-fail-on-main)
attempts: 3
tokens: 2664990
logs: .softfield/var/runs/20261201-174207/f279-14-folds-stay-as-you-left-them
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
