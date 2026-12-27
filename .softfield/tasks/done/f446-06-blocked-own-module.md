---
id: f446-06-blocked-own-module
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f446-05-plant-box-tests-to-coming]
commands: [cp, sed -i]
files:
  - factory_dashboard/planning.py
  - factory_dashboard/blocked.py
  - factory_dashboard/tickets.py
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_blocked.py
  - tests/factory_dashboard/test_tickets.py
---

### Goal
What the desk and a ticket's page say of a blocked ticket (its reason, whether the lead has looked, the fix on offer) lives in `factory_dashboard/blocked.py`, with its tests in `tests/factory_dashboard/test_blocked.py`; no page changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8), and follow f446-03's commit.
- To move from `factory_dashboard/planning.py`: `class BlockedFacts`, `def get_blocked_info`, `def _blocked`, with the constants only they read. `def _cant_start` and `def desk` stay.
- D5: the new module never imports `factory_dashboard/planning.py`. These three call nothing defined there but the pattern `_WORK_ON_BRANCH`, which moves with them; the rest they use comes from `factory_dashboard/coming.py` (`DeskItem`, `_when`) and the runner's modules.
- `factory_dashboard/tickets.py` imports `BlockedFacts` and `get_blocked_info` from the desk: from the new module now.
- Tests to move from `tests/factory_dashboard/test_planning.py`: the blocked group's, "Try again or Set aside a blocked ticket (F106 D3)", "the lead looks at a blocked ticket", "blocked ticket with lead's fix (f170-03)" and "what stands of the lead's fix on the desk (f170 review)", with their helpers.

### Done when
- `factory_dashboard/blocked.py` holds what the Context names and doesn't import `factory_dashboard/planning.py`
- the tests are in `tests/factory_dashboard/test_blocked.py`, none renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- `tests/factory_dashboard/test_planning.py` is under 4,000 lines and off `over_limit`
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
