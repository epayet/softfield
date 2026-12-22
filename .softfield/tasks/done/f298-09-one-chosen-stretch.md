---
id: f298-09-one-chosen-stretch
milestone: f298-after-the-queue-page-i-want
difficulty: 3
depends_on: [f298-08-fix-start-plate]
files:
  - factory_dashboard/line.py
  - factory_dashboard/overview.py
  - factory_dashboard/history.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_history.py
finding: f298-after-the-queue-page-i-want-F4
area: factory
---

## Goal
The Overview, its While you were away panel and the History page choose their stretch with one shared function, and a `since` in the future falls back to the last look on all three.

## Context
- The same lines (read `since` from the address, else `overnight` with the `SEEN` cookie, and the last look again when it is in the future) are written three times: in `overview` and `away_partial` in `factory_dashboard/overview.py`, and in `history` in `factory_dashboard/history.py`.
- The copy in `away_partial` sets `looked` only when `since` is missing or unreadable, so `/away?since=<a time in the future>` fails with an UnboundLocalError.
- `overnight` and `SEEN` live in `factory_dashboard/line.py`: put the shared function beside them. The Overview and the History also need the last look itself, for "since you last looked (20:00)".
- The lists of choices differ (the Overview has "the last hour"), so they stay where they are.

## Done when
- One function in `factory_dashboard/line.py` returns the last look and the chosen start; the three handlers call it and none reads `since` from the address itself.
- `/away`, `/` and `/history` with a `since` in the future answer 200 and show the stretch since the last look; with an unreadable `since`, the same.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 961
gate_failures: []
tokens: 1460669
```
