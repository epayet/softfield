---
id: f448-03-refused-press-on-the-thread
milestone: f448-when-the-runner-refuses-a-press
difficulty: 4
depends_on: [f448-01-refused-press-on-its-page]
files:
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/_partials/card_steps.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread_proposals.py
---

### Goal
A card's thread says which of its proposals didn't go through, and why.

### Context
- Decisions D1 to D4 in `.softfield/cards/f448-when-the-runner-refuses-a-press.md`; the picture is `.softfield/cards/f448-mockup/didnt-go-through.html` (Proposed, "The card's thread").
- `refused_press` in `factory_dashboard/coming.py` is the rule: call it, don't write it again. The plate's look is `.press-refused` in `factory_dashboard/static/dashboard.css`.
- `def _proposals` in `factory_dashboard/thread_proposals.py` builds the strip's `Proposal`s. **Leave `Proposal.state` as `open`:** `factory_dashboard/thread_since.py` compares it.
- `factory_dashboard/templates/_partials/card_steps.html` draws the strip, on the thread and on each proposal's page. `factory_dashboard/templates/thread.html` draws the note under it as `#steps-note`, and `redrawSteps` there replaces that id when the page refreshes itself.

### Done when
- a refused proposal's step says "didn't go through" in place of "open", with a red edge, on the thread and on every proposal's page; its key points stay
- on the thread, `#steps-note` shows the plate: "Plant it didn't go through" and "The runner said: …"; two different refused presses show one plate each, and one Approve plan that covers a mock-up and a plan shows one
- the plate comes before "Planted to build · held for you" when both hold
- while the owner's message waits for the lead, the steps say "being revised" and no plate shows
- on an open thread, a refusal appears by itself at the page's own refresh, with no reload
- a thread with nothing refused is drawn as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
