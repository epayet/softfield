---
id: f445-10-planting-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 4
max_diff: 5000                      # a move counts its lines twice: removed and added
depends_on: [f445-09-approvals-own-module]
commands: [cp, sed -i]
files:
  - runner/requests.py
  - runner/planting.py
  - runner/approvals.py
  - runner/board.py
  - runner/threads.py
  - runner/runs.py
  - AGENTS.md
  - .softfield/cards/f445-split-the-three-runner-modules-over.md
  - .softfield/project.toml
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_planting.py
---

### Goal
A card made or unmade without Claude (a plant, a clean-up gathered on its card, the set-up steps a project missed, a seed dropped, a merged card split off again) lives in `runner/planting.py`, with its tests in `tests/runner/test_planting.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9) and its Replan, and follow f445-09's commit.
- To move from `runner/requests.py`: the planting section, from `def _seed` to the end of `def _split`: `class _Planted`, `def _plant_card`, `def plant_missed_steps`, `def _gather`, `def _send_planted`, `def _plant`, `def _drop_seed`, `def _merge_commit`, with their constants (`LANE_LEFT_OUT`, `_NOT_OFFERED`, `_MISSED_NOTE`) and `_PROPOSAL_ID_RE`, which `def _reject` imports from here (D3).
- `runner/planting.py` may import `runner/approvals.py`, `runner/board.py` and `runner/threads.py`, never `runner/requests.py`. The kind `PLANT` stays named in `runner/requests.py` (D3).
- `offer_missed_steps` (in `runner/runs.py` since f445-02) imports `runner.requests` inside the function for `plant_missed_steps`: it imports this module there instead, and its count stays.
- D5: the sections on `drop_seed`, `split`, a taken name, where an idea came from and the clean-up card's gathering move. The missed steps' tests stay in `tests/runner/test_runs.py`: they drive `open_session`.
- Then D8. Last, item 1 of `AGENTS.md`: `runner/requests.py` reads and answers the owner's requests, and a kind with more than a small function goes to the module of what it changes.
- Under `## As built` in the card doc: each new module's and each of the three old files' line counts, against D1 and D9.

### Done when
- `runner/planting.py` holds those functions and doesn't import `runner/requests.py`
- the tests about them are in `tests/runner/test_planting.py`, none renamed or edited beyond imports and patch targets
- `over_limit` in `.softfield/project.toml` names none of `runner/loop.py`, `runner/requests.py`, `runner/session.py`, nor any file this card made
- `## As built` in the card doc gives the sizes landed
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/requests.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
