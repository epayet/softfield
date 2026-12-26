---
id: f438-03-one-way-into-the-factory
milestone: f438-clean-ups-from-reviews-8
area: factory
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/setup.py
  - runner/cli.py
  - tests/runner/test_setup.py
tests:
  - tests/runner/test_setup.py
  - tests/runner/test_requests.py
  - tests/runner/test_approvals.py
---

### Goal
`softfield create` and a setup from the Projects page add a project to the factory through one function.

### Context
D3 in `.softfield/cards/f438-clean-ups-from-reviews-8.md`.
- `def _create` in `runner/cli.py` and `def join` in `runner/setup.py` each call `register`, `publish_cards`, `first_card` and `plan_first_card`. Move those calls to `add_project(folder, db, name, at, *, begun=False)` in `runner/setup.py`, beside `join`; it returns whether it asked for the first card's plan (False without a card).
- **The one difference stays:** `join` passes `begun=True`, `_create` doesn't.
- Each caller keeps its own checks before the call. `_create` keeps its printed lines, in the same order, and still needs the first card's name for `hand_over`.
- `start_project` in `runner/setup.py` registers a project as "setting up" and asks for no plan: leave it.
- The tests to follow are in `tests/runner/test_setup.py`: `test_create_registers_the_project_last_and_hands_it_over` and `test_create_brings_a_forgotten_project_back`.

### Done when
- `runner/cli.py` no longer calls `register`, `publish_cards` or `plan_first_card`, and `join` calls only `add_project` for them
- a new test in `tests/runner/test_setup.py`: `softfield create --quick` on a forgotten project whose first card's thread has begun brings it back and asks for no plan. It passes on main too
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
