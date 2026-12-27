---
id: f446-08-replan-before-the-scheduler
agent: lead
milestone: f446-split-the-six-test-files-over
difficulty: 3
depends_on: [f446-07-developers-view-own-module, f445-10-planting-own-module]
files:
  - .softfield/cards/f446-split-the-six-test-files-over.md
  - .softfield/tasks/ready/f446-09-planner-job-tests.md
  - .softfield/tasks/ready/f446-10-review-job-tests.md
  - .softfield/tasks/ready/f446-11-developer-job-tests.md
  - .softfield/tasks/ready/f446-12-lead-job-tests.md
  - .softfield/tasks/ready/f446-13-waits-tests.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
The five moves left, out of `tests/runner/test_loop.py`, fit what F445 built: their sections, files and sizes are checked, fixed where wrong, and what was found is logged in the card doc (ADR 16 item 7).

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md`, F445's card doc in `.softfield/cards/` (its Decisions and what it says was built), then the sections of `tests/runner/test_loop.py` as it stands (Grep `^# ---` and `^def test_`).
- F445 moved out of it the tests of the pick, the plan, a run's life and following main. For each of the five tickets: is every section its Context names still there? Does a section nobody names belong to one of them, or to one of F445's modules?
- Does each target file stay under 4,000 lines with what it receives? If one would pass 3,600, split its list by the modules F445 made, never into a second file for the same module.
- Which helpers do three or more of the files need? Write in D4 where each goes, once.
- Will `tests/runner/test_loop.py` end under 4,000? If not, say which sections are left and add a ticket for the module they are about.
- Change only docs and tickets: no code, no test. Log it under `## Replan (f446-08)` in the card doc, one line a ticket, as `.softfield/cards/f290-runner-loop-py-is-6-500.md` does under its Replan.

### Done when
- every section and test the five tickets name is in `tests/runner/test_loop.py`
- `## Replan (f446-08)` in the card doc lists each ticket checked and what changed, or "unchanged", with the size expected of each file
- `tests/runner/test_tasks.py` passes, so every ready ticket passes pre-flight
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
