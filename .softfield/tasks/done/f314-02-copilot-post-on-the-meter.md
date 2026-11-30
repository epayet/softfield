---
id: f314-02-copilot-post-on-the-meter
milestone: f314-if-copilot-has-pacing-logic-it
difficulty: 2
depends_on: [f314-01-copilot-month-pace]
files:
  - factory_dashboard/templates/_partials/allowance.html
  - factory_dashboard/templates/_partials/allowance_bar.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
On the Overview, Copilot's month meter draws its pace as Claude's week does: the post, the striped stretch past it, the ghost, and its words.

### Context
The picture to build is `.softfield/cards/f314-mockup/copilot-pace.html`, Proposed (without its green marks, notes and example headings). Read D3–D5 in `.softfield/cards/f314-if-copilot-has-pacing-logic-it.md`. f314-01 put `copilot_pace` (a `WeekPace`) in the overview's context and the rate and ghost on Copilot's month row. The meter macro is `allowance_bar` in `factory_dashboard/templates/_partials/allowance_bar.html`, which today draws the post only for `Claude`/`seven_day`; `factory_dashboard/templates/planning.html` also calls it, for Claude's two windows. The Overview's allowance is `factory_dashboard/templates/_partials/allowance.html`; its phone rules are under the F254 comment in `factory_dashboard/static/dashboard.css`.

### Done when
- on `/`, Copilot's month meter has the dashed post at `copilot_pace.post`, and its words say "on pace · today's N%" when on pace
- over pace, the stretch past the post is striped and one line reads "Over pace: no milestone reading until about <until>; it still stands in for Claude's checkpoints", with no plate
- in the month's last 10%, no post and "last days: Copilot may use the whole month"
- the "at this rate" line shows under Copilot's month, as under Claude's meters
- the legend's post and stripe lines say what each means on Claude's week and on Copilot's month, as the mock-up words them
- `allowance_bar` no longer tests for `Claude`/`seven_day`: it draws the pace it is given; Claude's meters on `/` and `/planning` look as before
- the listed `tests:` pass, and fail without the change

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: stopped)
attempts: 3
tokens: 4824031
logs: .softfield/var/runs/20261130-224112/f314-02-copilot-post-on-the-meter
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
