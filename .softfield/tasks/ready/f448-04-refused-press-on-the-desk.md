---
id: f448-04-refused-press-on-the-desk
milestone: f448-when-the-runner-refuses-a-press
difficulty: 5
depends_on: [f448-01-refused-press-on-its-page]
files:
  - factory_dashboard/coming.py
  - factory_dashboard/planning.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
A card's box on the Planning desk says when a press on one of its proposals didn't go through, and why.

### Context
- Decisions D1 to D4 and D6 in `.softfield/cards/f448-when-the-runner-refuses-a-press.md`; the picture is `.softfield/cards/f448-mockup/didnt-go-through.html` (Proposed, "Your desk").
- `refused_press` in `factory_dashboard/coming.py` is the rule: call it, don't write it again. The plate's look is `.press-refused` in `factory_dashboard/static/dashboard.css`.
- In `factory_dashboard/planning.py`: `def _listed` reads each thread's open proposals with the requests made since; `def _bundle` and `def _with_proposals` put them in the card's box; `def _general_items` gives the general thread's one box each. `DeskItem` and `Part` are in `factory_dashboard/coming.py`.
- `since` on `DeskItem` is the example of an extra line in a box: how it is set, cleared when the box is on its way, and drawn in `factory_dashboard/templates/planning.html`.
- The "Didn't go through" group is for the owner's own words (`def _refused`): nothing is added to it.

### Done when
- the card's box, in Your answers wanted or To sign off, shows "Approve plan didn't go through" and the runner's reason, cut at two lines; the proposal's link in the box says "didn't go through"
- with two refused presses on one card, the box shows the latest one, and each refused proposal's link says it
- a proposal of the general thread shows it in its own box
- "Approve the lead's fix" on a blocked ticket, refused, shows in its card's box
- a box on its way, or one whose card waits for the lead, shows no such line; an archived thread stays off the desk
- the box keeps its place, its star and its count, and the desk with nothing refused is drawn as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
