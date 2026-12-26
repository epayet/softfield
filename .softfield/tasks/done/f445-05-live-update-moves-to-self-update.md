---
id: f445-05-live-update-moves-to-self-update
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 3
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f445-04-factory-plan-own-module]
commands: [cp, sed -i]
files:
  - runner/loop.py
  - runner/self_update.py
  - runner/cli.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_self_update.py
  - tests/runner/test_cli.py
---

### Goal
How Softfield follows its own main (moving the checkout it runs from, reinstalling, restarting the dashboard, noticing new code) lives in `runner/self_update.py`, beside the look for a newer release; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9), and follow f445-04's commit.
- To move from `runner/loop.py`: from `def _runner_code` to the end of `RESTART_NOTE`: `def code_at_start`, `def _new_code`, `def update_live`, `def _follow_main`, `def softfield_repo`, `def _reinstall`, `def _restart_dashboard`, `def _step`, `def _say_failed`, and `_CODE_AT_START`.
- `runner/self_update.py`'s docstring covers a release install only: one more sentence for the checkout.
- `runner/cli.py` calls `loop.softfield_repo` and `loop.update_live`: from `self_update` now.
- D4: tests patch `_reinstall` and `run_bounded` on `loop` for these functions: they patch them on `self_update` now. `check_newer` stays patched on `loop`, which calls it.
- D5: the tests that call these functions move to `tests/runner/test_self_update.py`; those that drive a run to see it restart stay.
- Then D8.

### Done when
- `runner/loop.py` holds none of those functions, and `runner/self_update.py` doesn't import it
- the tests that call them are in `tests/runner/test_self_update.py`, none renamed or edited beyond imports and patch targets
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` beside `runner/loop.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
