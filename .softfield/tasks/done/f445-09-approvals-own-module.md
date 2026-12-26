---
id: f445-09-approvals-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 5
max_diff: 9000                      # a move counts its lines twice: removed and added
depends_on: [f445-08-board-own-module]
commands: [cp, sed -i]
files:
  - runner/requests.py
  - runner/approvals.py
  - runner/board.py
  - runner/threads.py
  - runner/cli.py
  - runner/planner_job.py
  - runner/planner.py
  - runner/notify.py
  - factory_dashboard/proposal.py
  - factory_dashboard/board.py
  - factory_dashboard/thread_proposals.py
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_thread_messages.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/runner/test_order.py
  - .softfield/project.toml
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_approvals.py
---

### Goal
Approving a plan, a replan or an ADR, and merging a card into another (the only way a draft reaches main), live in `runner/approvals.py`, with their tests in `tests/runner/test_approvals.py`; nothing the runner or the dashboard does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9) and its Replan, and follow f445-08's commit. This code decides what may reach main (ADR 20 items 6 and 7): moved whole, no check reworded or reordered.
- To move from `runner/requests.py`: the approvals section, from `def _has_branch` to the end of `def _setup_checked`, less what f445-07 and f445-08 took: `def _outside`, `def _owners_marks`, `def ticket_problems`, `def _merge`, `def _merged`, `def auto_merge`, `def _put_back`, `def plan_clash`, `def _settle_clash`, `def _export`, `def _approve_plan`, `def _built`, `def _accept_adr`, with their constants (`BUILT`, `IN_THE_LANE`, `_GOES_FIRST`, `_PLAIN`, `SETUP_STOPPED`), and `def _answered_block`, which `def _drop_round` also calls.
- The kinds `ACCEPT_ADR`, `APPROVE_PLAN`, `FIRST`, `BUILD` and `BUILD_FIRST` stay named in `runner/requests.py` (D3). The moved code reads the last three: `BUILD` and `BUILD_FIRST` it takes from `runner/planner.py`; `FIRST` is a string of the requests' own, so it is defined in `runner/approvals.py` and named again in the requests.
- `def _has_branch` doesn't move: it is a word-for-word copy of the one in `runner/session.py`. The copy goes, and the moved code, `def _reject` and `def _split` import that one.
- `def _reject` and `def _split` stay for now; `_split` imports `_drafts` and `_undo` from here.
- `runner/approvals.py` may import `runner/board.py`, `runner/threads.py`, `runner/loop.py` (`keep_blocked_work`) and `runner/planner_job.py` (`catch_up_plan`, whose module imports `auto_merge` back inside a function), never `runner/requests.py`.
- `runner/cli.py` imports `ticket_problems`, `factory_dashboard/proposal.py` `plan_clash`, two dashboard modules `BUILT`: from here now. So do the four dashboard tests in `files:` that import `BUILT`, and `tests/runner/test_order.py` patches nothing but reads `requests._outside` and `requests._OUTSIDE`. Comments in `runner/planner.py` (`requests._drafts`), `runner/notify.py` (the modules of the owner items' kinds) and `tests/factory_dashboard/test_thread_proposals.py` (`requests._built`) take the new module (D2). `def _auto_merge`'s caller in `runner/planner_job.py` keeps its import inside the function, of the new module: its count stays.
- D5: the sections on the approvals, a merge, a replan's edits and a replan's blocked tickets move.
- D7: `runner/requests.py` lands at about 1,550 lines, so it leaves `over_limit`; `tests/runner/test_requests.py` too, if it passes under 4,000. Then D8.

### Done when
- `runner/approvals.py` holds the approvals and the merges and doesn't import `runner/requests.py`
- `runner/requests.py` is under 2,000 lines and off `over_limit`
- the tests about them are in `tests/runner/test_approvals.py`, at most 4,000 lines, none renamed or edited beyond imports and patch targets
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/requests.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
