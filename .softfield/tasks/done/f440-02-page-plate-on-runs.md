---
id: f440-02-page-plate-on-runs
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
agent: lead
depends_on: [f440-01-short-times]
files:
  - factory_dashboard/templates/_partials/page_plate.html
  - factory_dashboard/templates/runs.html
  - factory_dashboard/runs.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_runs.py
---

### Goal
The Runs page opens with the new page plate, lists only the runs that did something, and each row opens its own project's run.

### Context
The picture to build is Proposed under "/runs" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1, D3, D7 and D8 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- The macro `page_plate(name, numbers=[], note="")` goes in `factory_dashboard/templates/_partials/page_plate.html`; `factory_dashboard/templates/_partials/allowance_bar.html` is the example of a macro file. Later tickets use it on eight more pages, so it knows nothing about runs. Its styles join the readouts in `factory_dashboard/static/dashboard.css`, on the existing tokens.
- `def list_runs` in `factory_dashboard/runs.py` counts each run's jobs. A run with no job is left out, live ones too, unless the address has `all=1`.
- `def get_run` looks a run up by its name alone, and two projects' runs can share one (`20261226-104346`).
- `run_page` gives the page's project to `render` from the run it found: keep that.

### Done when
- the page has one h1, "Runs", in the plate, with the number of runs that had a job; the panel's own heading is gone
- at 390 px wide the plate is at most 72 px high and the page doesn't scroll sideways, measured in a browser
- a run with no job isn't listed; a line under the table says how many are left out, with a link that lists them; with none left out there is no such line
- the columns are Started (the link), Project, Command, How it went, Jobs, Minutes; How it went is the verdict, else running or stopped as a pill
- with one project there is no Project column, as today
- with two projects' runs of the same name, each row opens its own project's run; an address with no project, or another one's, still opens a run of that name
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
