---
id: f445-07-threads-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 4
max_diff: 4000                      # a move counts its lines twice: removed and added
depends_on: [f445-06-replan-before-the-requests]
commands: [cp, sed -i]
files:
  - runner/requests.py
  - runner/threads.py
  - factory_dashboard/planning.py
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/thread_since.py
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_threads.py
---

### Goal
What the owner's requests do to a card's thread (a message kept and queued for the lead, a proposal sent back, archive, star, whether its proposals are settled) lives in `runner/threads.py`, with its tests in `tests/runner/test_threads.py`; nothing the runner or the dashboard does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9) and its Replan.
- To move from `runner/requests.py`: `def _kept_card`, `def _plan_message`, `def _setup_thread`, `def _first_words`, `def _carry_on`, `def _tell_the_lead`, `def _archive`, `def _star`, `def _send_back`, `def _resolve_items`, `def read_asked`, `def _latest`, `def _rejected`, `def _settled`, `def _close_if_settled`, the type `Asked`, and what they read: `QUEUED_FOR_THE_LEAD`, `BY_YOU`, `SETTLED_NOTE`, `_SWITCHED`.
- What stays: `def _settles` (it reads the request kinds), `def _reject` (it needs the plan branch), `def _clear_out`.
- It is the lowest of the four modules: it imports none of the others, nor `runner/requests.py` or `runner/loop.py`. `PLAN_MESSAGE` it takes from `runner/planner.py` (D3).
- Point the dashboard's imports of the moved names at the new module: `factory_dashboard/planning.py`, `factory_dashboard/thread_proposals.py` and `factory_dashboard/thread_since.py` have them all (f445-06). The request kinds stay imported from `runner/requests.py`. A comment in `tests/factory_dashboard/test_proposal.py` names `requests._send_back`: the new module (D2).
- D5: the sections on `plan_message`, a thread starred, and the archive's and send back's tests move, though they send their request through `apply_requests`; the helpers they share stay in `tests/runner/test_requests.py` and are imported.
- Then D8, constants too: f447-05 takes `_SWITCHED` from the requests, and it is here now.

### Done when
- `runner/threads.py` holds those functions and doesn't import `runner/requests.py`
- the tests about a thread's messages, archive, star and settling are in `tests/runner/test_threads.py`, none renamed or edited beyond imports and patch targets
- every test in `tests/factory_dashboard/` passes with only its imports changed, if anything
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` beside `runner/requests.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
