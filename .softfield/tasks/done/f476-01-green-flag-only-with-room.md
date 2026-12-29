---
id: f476-01-green-flag-only-with-room
milestone: f476-does-green-flag-mean-it-s
area: factory
difficulty: 3
depends_on: [f440-29-fix-pace-is-drawn-not-tests, f472-01-last-hours-in-one-line]
files:
  - factory_dashboard/meters.py
  - factory_dashboard/templates/_partials/allowance_bar.html
  - factory_dashboard/templates/_partials/allowance.html
  - factory_dashboard/templates/history.html
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_history.py
tests:
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_history.py
---

### Goal
A meter's pace flag is green only when its window is 15 points or more under today's pace; closer than that it is yellow, with no stripes.

### Context
The picture to build is `.softfield/cards/f476-mockup/three-flags.html`, Proposed (without its orange outlines and notes). Read D1 to D5 in `.softfield/cards/f476-does-green-flag-mean-it-s.md`.
- **Add no noise** (owner): the bar alone says the state. No new line, plate or hover title; today's pace under the line stays out of the words, as D9 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md` settled.
- `def window_pace` in `factory_dashboard/meters.py` decides the state for every page. Add "under": not held, and `allowance.room(window, at)` is at least `allowance.ROOM - allowance.EPS`. `def room` is in `runner/allowance.py`: read it, don't change it.
- `def claude_pace` in the same file drops every state but "on" while the week's lever is on: it must let "under" through too.
- `factory_dashboard/templates/_partials/allowance_bar.html` draws the `under-pace` span for "on": draw it for "under" only. The CSS already makes the post green only after that span, so it needs no change.
- In `factory_dashboard/templates/_partials/allowance.html`, two legend lines change. The `pace` swatch's line starts "yellow flag: today's pace, where over pace starts;" and keeps its two parts on Claude's week and Copilot's month. The `under-pace` swatch's line is "green flag and stripes: 15 points or more under today's pace".
- The `k-pace` line in `factory_dashboard/templates/history.html` reads "pace that day, its flag green 15 points or more under it; past it on Claude's week, lead tickets go after the developers'".
- Existing tests that call a small gap green (search both test files for `under-pace`) now describe the normal pace: 30% used at a 33% pace in the first test file, 20% at 21% and 25%, and 11% at 25% in the second. Change them to say yellow and no stripes, and keep a green case for each page with a gap of 15 points or more (11% used with a reset in 3 days, 7 hours and 12 minutes is a 47% pace).
- Two existing tests in `tests/factory_dashboard/test_meters.py` now answer "under", not "on": `test_copilot_pace_on_under_pace_line` (30% at 48%) and the `later` case of `test_window_pace_is_the_pace_of_one_fixed_window_at_a_given_time` (20% at 45%).

### Done when
- with the week at 30% and its pace at 33%, the Overview and the Planning page draw a post at 33%, no `under-pace` and no `over-pace` span, and the post and its flag are `var(--hazard)` by their computed colour in a browser test
- at that same 30%, the week's meter on both pages has no plate and doesn't write today's pace; only the post's hover title has the number, as before
- with the week at 11% and its pace at 47%, both pages draw the green stripes, and the post and flag are `var(--good)` by their computed colour
- both hold with the week's lever on too; with the lever on and the week over its pace, there is still no post, stripe or plate
- `window_pace` answers "under" at exactly 15 points under the pace line and "on" at 14
- Copilot's month at 30% with its pace at 48% is still green; at 40% it has a yellow flag and no stripes
- a History pick follows the same rule, for the time it was picked
- over the pace, and in a window's last 10%, nothing changes
- the legend and the History's line have the words above, and "its flag green under it" is on neither page
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 7321
gate_failures: ['task-tests', 'task-tests']
tokens: 10706779
```
