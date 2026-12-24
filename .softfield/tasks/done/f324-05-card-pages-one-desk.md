---
id: f324-05-card-pages-one-desk
milestone: f324-the-planning-page-for-softfield-is
agent: developer
difficulty: 2
depends_on: [f324-02-one-desk-one-poll]
files:
  - factory_dashboard/planning.py
  - factory_dashboard/thread.py
  - factory_dashboard/proposal.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_proposal.py
---

### Goal
A card's thread page and a proposal's review page build the owner's desk once per request instead of twice. Nothing on the pages changes.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` (D2, D8).
- `factory_dashboard/planning.py`, `desk_trail`: it builds a desk for the Previous and Next links, then `top_bar` in `factory_dashboard/app.py` builds a second one for the Planning tab's count. Make `desk_trail` take the desk's waiting items (what `waiting_for_you(desk(conn, project, now))` returns) and the path, instead of building them.
- `factory_dashboard/thread.py`, `thread_page`, and `factory_dashboard/proposal.py`, `proposal_review`, are its only two callers: each builds the waiting items once, hands them to `desk_trail`, and passes `"planning_count": len(...)` to `render`, as `planning()` in `factory_dashboard/planning.py` does since f324-02.
- Test by counting: replace `desk` with one that counts its calls and still answers. `top_bar` imports `desk` from `factory_dashboard.planning` when it is called, so count there and in the page's own module, together.

### Done when
- one GET of `/planning/<card>` builds one desk, and so does one GET of `/planning/<card>/proposals/<id>`
- "N of M waiting for you", Previous, Next and the Planning tab's count are the same as before
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1389
gate_failures: []
tokens: 3395526
```
