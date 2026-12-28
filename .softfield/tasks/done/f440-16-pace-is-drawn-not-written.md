---
id: f440-16-pace-is-drawn-not-written
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/_partials/allowance.html
  - factory_dashboard/templates/_partials/allowance_bar.html
  - factory_dashboard/templates/planning.html
tests:
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
Under the pace, the Overview's Agent allowance and Planning's lead's window no longer write today's pace: the dashed post on the bar shows it.

### Context
The picture to build is Proposed under "/planning" and "/ (Next in line and the week)" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D9 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- "under pace · today's 58%" is written in `factory_dashboard/templates/_partials/allowance.html` (Claude's week and Copilot's month) and in `factory_dashboard/templates/planning.html` (`#lead-window`).
- "18 points under today's pace" is `room.words` on the Room to spare plate, in `macro pace_plate` of `factory_dashboard/templates/_partials/allowance_bar.html`, which both pages use. The runner uses the same words in a job's reason: leave `runner/` alone.
- The tests that pin the old words are found by "under pace · today's" and "points under today's pace" in `tests/factory_dashboard/test_meters.py`. They now check that the words are gone and that the post is still drawn.

### Done when
- neither page says "under pace · today's …", for Claude's week or Copilot's month
- the Room to spare plate says "Room to spare" and "Claude takes developer tickets too", with no line about points
- the bar is as today: its fill, its thin green stripes, its dashed post, and the post's hover title with the number
- the Over pace and Last hours plates, Copilot's "Over pace" line, and "How to read the allowance" keep their words
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1101
gate_failures: []
tokens: 1274952
```
