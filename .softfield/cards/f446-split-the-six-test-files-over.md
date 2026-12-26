# Milestone F446: Split the six test files over the 4,000-line limit (test_loop.py and test_requests.py in tests/runner;…

> **State:** idea · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
Split the six test files over the 4,000-line limit (test_loop.py and test_requests.py in tests/runner; test_overview.py, test_app.py, test_planning.py and test_board.py in tests/factory_dashboard) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend.

1. May need a rule change first: test_loop.py (10,935 lines) is big because the tests that drive the scheduler stay with the scheduler.
2. Best after the runner split: Splitting runner/loop.py and runner/requests.py moves part of their tests out too.
