---
id: f446-13-waits-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 5
max_diff: 7000                      # a move counts its lines twice: removed and added
depends_on: [f446-12-lead-job-tests]
commands: [cp, sed -i]
files:
  - tests/runner/conftest.py
  - .softfield/cards/f446-split-the-six-test-files-over.md
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_waits.py
---

### Goal
The tests of Claude's limits (parking a job, the reserve and its levers, the 5-hour window, a fresh reading, an expired login) move from `tests/runner/test_loop.py` to `tests/runner/test_waits.py`, and no test file is over its limit any more; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and its Replan, and follow f446-12's commit. The code is `runner/waits.py`.
- To move: "parking and the reserve", "Claude's 5-hour window", "A card may use Claude's reserve", "a fresh reading of Claude's windows at the start of a session", "an expired login holds Claude's jobs", "Claude alone: a developer ticket waits for it". Where F445 made a module for a part of these (parking a Claude job, its login item), the tests about that part go to its file (D3).
- Staying (D3): the owner's pause and resume, Run this now, the run that holds with nothing to run, the rounds over several projects.
- D4, D7 as f446-09 did.
- D6: `tests/runner/test_loop.py` leaves `over_limit`. If the list is empty then, the key and its comment go too, as no `over_limit` means none.
- Under `## As built` in the card doc: the line counts of every file D1 names, against its estimates.

### Done when
- each test named above is in `tests/runner/test_waits.py` or the file of F445's module it is about, none renamed or edited beyond imports and patch targets
- the folder's tests count the same before and after
- `tests/runner/test_loop.py` is under 4,000 lines and off `over_limit`, which names no test file
- `## As built` in the card doc gives the sizes landed
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
