---
id: f133-06-a-page-projects-first-card-takes-its-series
milestone: f133-each-project-has-its-own-series
agent: lead
difficulty: 4
depends_on: []
finding: f133-each-project-has-its-own-series-F1
files:
  - runner/setup.py
  - runner/requests.py
  - runner/prompts.py
  - runner/instructions/bootstrap.md
  - factory_dashboard/coming.py
  - factory_dashboard/projects.py
  - factory_dashboard/templates/projects.html
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/projects.js
tests:
  - tests/runner/test_setup.py
  - tests/runner/test_requests.py
  - tests/runner/test_prompts.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
A project started from the Projects page gets its first card in its own series (B1 for "Bird log"), not M1.

### Context
Review finding F1. `init` writes `series = "b"` for bird-log, but `start_project` in `runner/setup.py` still writes the card as `m1` (`FIRST_CARD`, the `"m1"` it gives `seed_card`, and `form`, which reads the heading back as "Milestone M1"). So the project starts at M1 and its next card is B1, against D3 in `.softfield/cards/f133-each-project-has-its-own-series.md`.
- **One rule, one place, in `runner/setup.py`:** the first card's name is `<series>1-first-version`, the series from `planner.project_series` of the project's folder. It replaces `FIRST_CARD`. A project with no series reads as `m1`, so one started before this change, still being set up, keeps its M1 thread.
- **Beside it, one function** giving the thread a project's setup answers on while it is being set up (from its `projects` row: `repo` and `paused`), None otherwise. A row with no repo reads as `m1`; never read the current folder for it. Its callers: `_plan_message`, the end of the ADR 00 approval and `_new_project` in `runner/requests.py`; `_waits_for_setup` in `factory_dashboard/coming.py`; the setup strip and the plate's link in `factory_dashboard/projects.py`.
- **The pages name the real card:** `_SETUP_NEXT` in `factory_dashboard/projects.py`, the strip's "M1 →" link in `base.html`, "Answer on its first card" in `projects.html`, and `handle_start_done` in `projects.js`, which takes the link from the new plate it has just read instead of writing `/planning/m1`.
- **The setup's words:** "M1" in `SETUP` and `SETUP_SAID` in `runner/prompts.py`, and in "From the Projects page" in `runner/instructions/bootstrap.md`, becomes the project's first card. That section also says to keep `series` as it is: the first card is written already.
- `tests/runner/test_loop.py` uses `setup.FIRST_CARD` and the old prompt words: update it too.

### Done when
- "Bird log" started from the page has `.softfield/cards/b1-first-version.md`, headed `# Milestone B1: First version of Bird log`, on its board as B1, and `form` reads its values back
- its `setup` job is queued on `b1`, and the owner's message on B1 queues another `setup` round; one on any other card still queues a planner
- approving ADR 00 from B1's thread asks for B1's plan
- the plate, the strip, the slip after Start it and a waiting thread's line all name and link B1
- a project being set up whose project.toml has no `series` still talks on M1
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
