---
id: f456-02-who-is-steering
milestone: f456-in-the-weekly-report-show-how
agent: lead
difficulty: 3
depends_on: [f456-01-report-ideas-name-the-report, f357-04-weekly-report-reads-turn-downs, f454-01-room-in-the-weekly-report]
files:
  - factory_dashboard/reports.py
  - runner/review_job.py
  - runner/planner_job.py
  - runner/prompts.py
  - tests/runner/test_review_job.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
tests:
  - tests/runner/test_review_job.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
---

### Goal
The weekly report's brief says how many of the week's new cards were the owner's own ideas, how many the factory suggested, and how many suggestions the owner edited or turned down, and asks for one bullet on it.

### Context
Read "What I found" and D1 to D6 in `.softfield/cards/f456-in-the-weekly-report-show-how.md`. Write the tests first.
- **The count:** a function in `runner/review_job.py`, beside `def idea_answers`, over the `plant` and `turn_down` rows of `owner_requests`. Whose idea it was: `def plant_origin` in `runner/planner.py`, or the lead's when the request has a `subject`. The card is the path in the request's `result` (`planted .softfield/cards/<key>.md…`). For turn-downs, use the reader f357-04 made: an idea's latest answer decides.
- **The week** is `def monday_of` in `factory_dashboard/reports.py` on the request's `created`. Compare times as datetimes: their offsets differ.
- **Where it goes:** `Steering`, a dataclass in `factory_dashboard/reports.py`, on `Week` and on its `previous`, filled by `def report_scopes` in `runner/planner_job.py` for every scope. Follow what f454-01 did for the whole factory.
- **The words:** `def week_numbers` in `runner/prompts.py` writes the line; `def report_prompt` adds the ask, following `LAST_ATTEMPTS`.
- `factory_dashboard/reports.py` can't import `runner/planner.py`: `runner/prompts.py` imports `reports.py`.

### Done when
- a week with two owner's plants, one review's idea, one report's, one Projects page's and one seed of the lead's gives 6 new cards: 2 the owner's own, 4 suggested, by source
- three `Simpler:` lines gathered on one card give 1 suggested card, named as a clean-up card holding 3 lines; a line added the week after makes no new card that week
- refused, cancelled and "planted already" requests aren't counted
- `edited: true` on a suggestion counts as edited; the owner's own plant never does
- an idea turned down counts in the week it was turned down; turned down then planted, it is a card and not a turn-down; two projects' ideas with the same id both count
- a plant on Sunday 23:30 local time and one on Monday 00:30 fall in different weeks, with the time zone set to another than the machine's
- the brief has the line for the whole factory and for each project, each beside the week before's; a week with no new card and no turn-down says 0
- the ask is one bullet, in the whole factory's What changed: who is steering, in plain words, clean-up cards named apart, with no advice to plant more or less
- the asks on last attempts and on lead tickets say one bullet each
- the Reports page shows what it did, and doesn't compute these numbers
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
