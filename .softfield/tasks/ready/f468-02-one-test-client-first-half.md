---
id: f468-02-one-test-client-first-half
milestone: f468-clean-ups-from-reviews-17
difficulty: 3
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/conftest.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_jobs.py
  - tests/factory_dashboard/test_runs.py
  - tests/factory_dashboard/test_agents.py
  - tests/factory_dashboard/test_tickets.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_eligibility.py
  - tests/factory_dashboard/test_bench.py
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_jobs.py
  - tests/factory_dashboard/test_runs.py
  - tests/factory_dashboard/test_agents.py
  - tests/factory_dashboard/test_tickets.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_eligibility.py
  - tests/factory_dashboard/test_bench.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
The conftest and nine of the dashboard's test files get their test client from `_client`, instead of building it by hand.

### Context
D2 in `.softfield/cards/f468-clean-ups-from-reviews-17.md`. `def _client` in `tests/factory_dashboard/conftest.py` makes the app, sets its clock to `NOW` and returns the client: the three lines the tests repeat.
- **First give it two arguments with defaults:** `_client(db: Path, project: str = PROJECT, now: datetime = NOW)`. The callers it has today don't change.
- **Then search each listed file for `create_app(`** (don't read the files whole) and replace the three lines, `create_app`, `dependency_overrides[get_now]` and `TestClient(...)`, with one call. There are 6 places in the conftest itself, 17 in the card's tests, 6 in the jobs', 4 each in the agents' and the runs', 3 in the tickets', and one in each other file.
- `tests/factory_dashboard/test_memory.py` passes its project, `"softfield"`.
- `def test_agents_with_no_job_in_30_days_are_folded_away` in `tests/factory_dashboard/test_agents.py` changes the clock halfway: it asks for a second client with `now=NOW - timedelta(days=40)`.
- **Leave one by hand** in `tests/factory_dashboard/test_runs.py`: the `/runs` page of `own_db`, which sets no clock.
- The fixtures keep their names, docstrings and rows. `TestClient` stays imported where a type names it.

### Done when
- in the listed files, `create_app(` is called in `_client`, and in the one place left in the runs' tests, only
- the imports of `create_app`, `get_now` and `TestClient` that nothing uses any more are gone
- no test is removed and no assertion changes
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
