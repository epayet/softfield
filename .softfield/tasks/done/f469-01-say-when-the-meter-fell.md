---
id: f469-01-say-when-the-meter-fell
milestone: f469-in-the-weekly-report-s-line
area: factory
agent: lead
difficulty: 2
depends_on: []
files:
  - factory_dashboard/reports.py
  - runner/prompts.py
  - tests/factory_dashboard/test_reports.py
  - tests/runner/test_prompts.py
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/runner/test_prompts.py
---

### Goal
The weekly report's brief says when Claude's meter fell back within its week, and asks for no verdict on the 15 points from such a week.

### Context
Read "What I found" and D1 to D3 in `.softfield/cards/f469-in-the-weekly-report-s-line.md`. Write the tests first.
- **The numbers:** `def claude_week` in `factory_dashboard/reports.py` already has the week's readings; `class ClaudeWeek` gets the falls (D1). What it gives today (`unused`, `full_since`) doesn't change.
- **The line:** `def _claude_numbers` in `runner/prompts.py` writes one week's numbers, for the week and the week before (D2). Times go through `when` in `runner/allowance.py`.
- **The ask:** `ROOM_LINE` in `runner/prompts.py`, added by `def report_prompt`. D3's sentence is a text of its own, added after it only when there is a fall.
- The tests to follow: `test_a_spent_week_ran_out_at_its_first_full_reading_not_its_last` in `tests/factory_dashboard/test_reports.py`, and `test_the_report_prompt_judges_the_room_line_by_claudes_own_week` in `tests/runner/test_prompts.py`.

### Done when
- readings of 72% on 25 Dec 00:32 UTC and 0% at 00:37, then 89%, all with the same reset, give one fall: 72% to 0%, at 00:37 UTC; `unused` is still 11%
- a week whose readings only rise, or dip by one point, has no fall; two falls in one week are both given
- the next week's first reading, with its own reset, is not a fall, and neither is another agent's reading
- readings whose times have different offsets are compared as times, not as text
- the brief's line gives the fall's two shares and its day and time in local time (tested with a time zone other than the machine's), for the week and for the week before
- with a fall in either week, the ask says to give when and how much the meter fell, and to draw no verdict on the points from that week; its points come from `ROOM`, as the rest of the ask does
- with no fall in either week, the line and the ask are the same as today, word for word
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
