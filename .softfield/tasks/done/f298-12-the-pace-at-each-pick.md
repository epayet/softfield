---
id: f298-12-the-pace-at-each-pick
milestone: f298-after-the-queue-page-i-want
difficulty: 4
depends_on: [f298-11-the-reasons-fold]
files:
  - factory_dashboard/history.py
  - factory_dashboard/overview.py
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
  - tests/factory_dashboard/test_overview.py
agent: lead
area: factory
---

## Goal
"When it was picked" shows the pace of Claude's week and Copilot's month at that moment, and says in words what the white bar and the dashed yellow post are.

## Context
- Read D12 in `.softfield/cards/f298-after-the-queue-page-i-want.md`. The picture is the Proposed side of `.softfield/cards/f298-mockup/newest-first.html`, its F123 card for a pick made over the pace.
- The rule is `pace_line` and `in_sweep` in `runner/allowance.py`. `claude_pace` and `copilot_pace` in `factory_dashboard/overview.py` each turn it into a `WeekPace` for now. Give the shared part (state, post, used, pace of one fixed window at a given time) one function there, which both call and the History calls with the job's start; no second copy of the rule.
- The week keeps back `1 - WEEK_MARK`, Copilot's month nothing, as those two functions do. `WINDOWS` in `factory_dashboard/history.py` lists the plate's meters.
- `allowance_bar` in `factory_dashboard/templates/_partials/allowance_bar.html` already draws the post and the stripe when it is given a pace.
- A pick's stored readings carry `resets_at`, so older picks get their pace too. A real one to check by: on 3 December at 03:49 UTC the week was at 74%, reset 7 December 16:00 UTC, pace 35%.

## Done when
- Claude's week reads "20% · pace 23%" and Copilot's month "40% · pace 84%", each with the dashed post at its pace; Claude's 5-hour has no pace, and reads as before.
- The pace is the one at the job's start, not now's: a test has two picks in one week with two different paces, and one with the numbers of 3 December above.
- Past its pace, a meter is striped from the post to its fill, as on the Overview.
- In the last 10% of a week or month there is no post, and the words say "last 10%" in place of the pace. A reading with no reset shows no pace.
- When Claude's week was past its pace, the closed fold's line ends with "· Claude over pace"; otherwise it says nothing more. Copilot's pace never adds to it.
- Under the meters, "pace that day: past it on Claude's week, lead tickets go after the developers'" with the post as its key, only when a pace shows; and "kept back from here: the 5-hour's last 25% for you, the week's last 30% for planning and reviews" with the white bar as its key, its numbers worked out from the marks, naming only the Claude meters that show.
- The Overview's and the planning page's meters are unchanged.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
