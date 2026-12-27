---
id: f444-03-a-wait-takes-the-switches-only
milestone: f444-clean-ups-from-reviews-11
area: factory
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/switches.py
  - runner/requests.py
  - runner/loop.py
  - runner/waits.py
tests:
  - tests/runner/test_switches.py
  - tests/runner/test_requests.py
  - tests/runner/test_loop.py
---

### Goal
`take_switches` takes the reserve switches alone; while the factory runs, a pause or a resume is taken by `take_pauses` only.

### Context
D3 in `.softfield/cards/f444-clean-ups-from-reviews-11.md`. `runner/**` is protected: the changed test first.
- `runner/switches.py`: `def take_switches`, `def take_pauses` and the `_STATE_ONLY` constant, which only `take_switches` reads and which goes. A reserve request on a card still waits for the pick, as it commits.
- `runner/loop.py`, `def apply_owner_requests`: `take_pauses` runs first and has already called `sync_pause`. If the pause still holds, take the switches and return; the save-and-restore of `owner_pause`, the second `sync_pause` and the save after them go (`_take_switches` saves the state).
- `def _pause` stays: `take_pauses` and `apply_requests` use it. `apply_requests` keeps taking a pause and a resume, for the commands run while no runner is live.
- `tests/runner/test_switches.py`: `test_the_pause_and_resume_requests_are_taken_during_a_wait` pins the old behaviour. Rewrite it in place to say the opposite; no other test there changes its assertions.
- Bring the words up to date where they say a wait takes the pause or the resume: the docstrings of the three functions that take or call the switches, one of them in `runner/waits.py`, and the heads of `runner/requests.py` and `runner/switches.py`.

### Done when
- with an open pause, resume and `five_hour` switch, `take_switches` applies the switch, leaves the other two open and leaves `owner_pause` as it was
- while the factory is paused, a switch pulled on the dashboard is still taken at the next poll, and a plant still waits for the resume
- a resume still ends the pause only on a clean main, and what was sent meanwhile is applied in the same call
- no test in `tests/runner/test_loop.py` changes its assertions
- `runner/switches.py` and `runner/loop.py` are each shorter than before
- the listed `tests:` pass, and the rewritten one fails without the change
- all gates pass (see `docs/workflow.md`)
