---
id: f437-03-green-up-to-the-pace
milestone: f437-i-think-we-already-have-logic
difficulty: 3
depends_on: [f437-02-room-to-spare-plate]
files:
  - factory_dashboard/overview.py
  - factory_dashboard/templates/_partials/allowance.html
  - factory_dashboard/templates/_partials/allowance_bar.html
  - factory_dashboard/templates/planning.html
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_history.py
---

### Goal
A meter under its pace shows how far under in green: thin green stripes from what is used up to today's pace, and a green post and flag there.

### Context
The picture to build is `.softfield/cards/f437-mockup/under-pace.html`, Proposed (without its orange outlines and notes). Read D6 in `.softfield/cards/f437-i-think-we-already-have-logic.md`, then the `allowance_bar` macro in `factory_dashboard/templates/_partials/allowance_bar.html`, which every meter uses, and `claude_pace` in `factory_dashboard/overview.py`.
- The stretch is a span of its own, `under-pace`, just before the post's span, the mirror of `over-pace`: it starts at `rfill` and ends at `rpost`, the two rounded numbers already there. The post's own markup stays as it is: CSS colours the post that follows an `under-pace` span.
- `WeekPace.state` "on" means under the pace line. Don't compute the pace again.
- `claude_pace` answers None while the week's "keep board order" lever is on. It now answers with the lever on too, but only when the state is "on": over the pace or in the last hours it stays None, as the lever makes them hold nothing.
- f437-02 added `_room_client` to `tests/factory_dashboard/test_overview.py`: a client with the week's use, its reset and the levers as arguments (`switches={"week": …}` turns the week's lever on). `tests/factory_dashboard/test_planning.py` uses it too, but never with the lever on.
- f437-02's "Room to spare" plate (`.stop-plate.room`) shows under the same meter from 15 points under the pace. It stays as it is. No test checks its colour yet.
- The words "on pace · today's 33%" become "under pace · today's 33%" on the Overview and the Planning page. Existing tests assert the old words: change them.

### Done when
- with the week at 30% and its pace at 33%, the Overview and the Planning page draw the stripes from 30% to 33%, and the post and its flag are `var(--good)`, checked by the computed colour in a browser test
- the same with the week's lever on; with the lever on and the week over its pace, there is still no post, stripe or plate
- with the week at 11%, its pace at 47% and the week's lever on, the Planning page shows the green stripes and the "Room to spare" plate together, and the plate's title is `var(--good)` by its computed colour
- Copilot's month and the History's "When it was picked" meters show the same green when under their pace
- over the pace, the yellow post, flag and stripes are unchanged, and no `under-pace` span is drawn
- in the last 10% of a window, or with no reading, neither the stripes nor the post show
- "How to read the allowance" has the mock-up's wording for the post and the green stripes, and keeps the rest of both existing lines (the part the mock-up cuts with "…"); the History's line under its meters says the flag is green under the pace and yellow past it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 541
gate_failures: []
tokens: 20173
```
