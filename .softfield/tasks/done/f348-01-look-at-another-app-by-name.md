---
id: f348-01-look-at-another-app-by-name
milestone: f348-from-a-softfield-session-i-want
difficulty: 2
depends_on: [f346-01-the-app-names-its-database]
agent: lead
area: factory
files:
  - runner/look.py
  - runner/cli.py
  - runner/prompts.py
  - runner/planner.py
tests:
  - tests/runner/test_look.py
  - tests/runner/test_cli.py
---

## Goal
`softfield look sql --app <project> "<one SELECT>"` reads the app database of another registered project by its name, from any repo; a bare `--app` still reads this project's.

## Context
- Decisions D1 to D3 in `.softfield/cards/f348-from-a-softfield-session-i-want.md`; the rule is `.softfield/adr/60-look-at-another-projects-app-database.md`, which amends item 1 of `.softfield/adr/56-jobs-can-look-at-a-projects-app-database.md`. Leave both ADRs as they are.
- Today: `--app` is a `store_true` flag on `look sql` in `runner/cli.py` (the `look_sql` parser), dispatched to `look.app_sql(repo, args.query)` further down in the `look` branch.
- Projects by name: `metrics.projects_in_order` in `runner/metrics.py` (leaves out forgotten ones) on `config.machine_metrics_db()`; `_project_configs` in `runner/cli.py` shows how the runner opens it.
- The briefs that tell jobs about `--app`: `runner/prompts.py` (the planner's and review's "look sql" lines) and `runner/planner.py` (the "project's app database with `--app`" line).
- Existing `--app` tests and fixtures: `tests/runner/test_look.py`, section "look sql --app (ADR 56)".

## Done when
- `look sql --app travel-companion "SELECT …"` and `look sql "SELECT …" --app travel-companion`, run with another repo as the current project, read travel-companion's app database (a test with two registered projects in a temporary metrics database).
- `look sql --app "SELECT …"` and `look sql "SELECT …" --app` read this project's app database, as today.
- An unknown or forgotten name exits non-zero with one line that lists the known project names; an archived project's name is read.
- The planner's and review's briefs mention `--app <project>` for another project's app.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
