---
id: f358-02-on-its-way-bay
milestone: f358-the-queue-page-has-a-couple
difficulty: 3
depends_on: [f358-01-every-request-on-its-way]
files:
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
The queue page shows the owner's requests on their way in one "On its way" bay above the line, in place of today's one-line strip.

## Context
- The picture to build: `.softfield/cards/f358-mockup/on-its-way-bay.html` (Proposed).
- Read `.softfield/cards/f358-the-queue-page-has-a-couple.md`, D3 to D5.
- The rows come from `queue.pending` (f358-01): `project`, `what`, `becomes`, `joins`, `link`, `change`.
- The page: `factory_dashboard/templates/queue.html`. The strip to remove is the `{% for p in pending %}` loop. Rows follow the `row` macro's shape, and the fold follows `#q-more-go`. The script at the bottom already keeps any `details` with an id open across the 30 s refresh.
- The look: the `.queue-page` rules in `factory_dashboard/static/dashboard.css`. Remove `.queue-page .way` and `.queue-page .way b` once nothing uses them. No new colour or token: the dashed `--opus` is the page's "on its way" mark. Ornament (corner ticks, the head's stripe) uses the ink, the rules and the hazard stripe only.

## Done when
- With open requests, a bay headed "On its way", with its count and "at the runner's next pick, after the job it is on", sits at the top of `.q-cols`, before the fast lane and Jobs. With none, there is no bay.
- "Joins the line" lists the rows with `joins` (a `+` where the number goes); "Changes, nothing runs" lists the rest. Each sub-head shows only with rows.
- Each row shows the project plate (when there are several projects), `what`, a "changed" or "cancelling" tag when `change` says so, and `becomes`. The whole row links to `link`, or is plain text when there is none.
- Beyond 4 rows, the rest fold under "N more on its way" (`details id="q-more-way"`), which stays as the owner left it across the refresh.
- Today's strip and its CSS are gone; the page looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1308
gate_failures: []
tokens: 3641550
```
