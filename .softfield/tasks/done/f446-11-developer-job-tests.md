---
id: f446-11-developer-job-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 5
max_diff: 8000                      # a move counts its lines twice: removed and added
depends_on: [f446-10-review-job-tests]
commands: [cp, sed -i]
files:
  - tests/runner/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_developer_job.py
---

### Goal
The tests of what a developer's ticket goes through (its attempts, its gates, its last attempt, its merge, a red main) move from `tests/runner/test_loop.py` to `tests/runner/test_developer_job.py`; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and its Replan, and follow f446-10's commit. The code is `runner/developer_job.py`.
- To move: a first attempt that merges, a retry's gate output and hint, a structure failure, skipped tests, formatting, an attempt that changes nothing, a timeout and what the retry is told, a stopped or lost attempt, the last attempt on Sonnet or Copilot; "a red main blocks nothing" (its lead tests too: they go with the developer's; the red main is in `runner/ticket_checks.py` since F447); a developer's half of "building on the work"; "developers on Ollama Cloud", a stop during the gates; "routing" and "room to spare" where the test is about who takes an attempt.
- Also to move: the two tests of "the metrics database"; from "the database's projects and tickets", a merge's record, its rating and the running ticket; the two interrupted attempts under "developers on Ollama Cloud" and the local one under "recovery after an interruption"; the warm-up's two under "what the run is doing"; the console's header and failed gate; `test_claude_as_developer_reads_the_projects_language_guide`.
- Staying (D3): the dry run and the order tickets go in, wherever F445 left them; the console's tests move only when they are about a developer's ticket.
- A test that needs both a developer's and a lead's ticket goes with the job its name is about.
- D4, D7 as f446-09 did.

### Done when
- each test named above is in `tests/runner/test_developer_job.py`, none renamed or edited beyond imports and patch targets
- the folder's tests count the same before and after
- `tests/runner/test_developer_job.py` is at most 4,000 lines
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
