---
id: f448-01-refused-press-on-its-page
milestone: f448-when-the-runner-refuses-a-press
difficulty: 5
depends_on: []
files:
  - factory_dashboard/coming.py
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_proposal.py
---

### Goal
A proposal whose latest press the runner refused says so above its buttons, with the runner's reason.

### Context
- Decisions D1 to D4 in `.softfield/cards/f448-when-the-runner-refuses-a-press.md`; the picture is `.softfield/cards/f448-mockup/didnt-go-through.html` (Proposed, "The proposal's page"), without its "Send the reason to the lead" button and the words "or let the lead fix it": f448-02 adds both.
- `runner/planner.py` (read only): `def proposal_state`, `def proposal_requests` and `WORKED`, how a worked result starts. `runner/requests.py` (read only): `def owners_words`, `FIRST` and `CANCELLED_BY_YOU`.
- The rule goes in `factory_dashboard/coming.py` as `refused_press(proposal, card, requests)`: two later tickets call it. `requests` are those made since the lead's reply, as `_since` in `factory_dashboard/thread_proposals.py` gives them.
- `def _standing` in `factory_dashboard/thread_proposals.py` builds what `factory_dashboard/templates/proposal.html` draws in `#actions`; `standing.said` is the grey line in `#review-status`.
- A press adds `on-its-way` to `#actions`, and the poll swaps only the text in `#review-status` (`factory_dashboard/templates/_partials/request.html`), so the page stays "On its way" after an answer. Send back's handler reloads the page; comments being typed are kept in the tab by `factory_dashboard/static/deck.js`.
- Follow `def test_pressing_approve_shows_it_on_its_way_at_once_and_after_a_reload` in `tests/factory_dashboard/test_thread_proposals.py` for the browser test.

### Done when
- `refused_press` gives the press's name, the reason and when it was pressed for a refused Approve plan, Approve first, Accept ADR, Plant it, a merge's Approve and a Reject, each named as its button
- it gives nothing when: a later press is on its way or worked; the latest request is a send-back; the `approve_plan` has a value other than none or `first`; the owner cancelled the seed
- the page shows the plate above the buttons: "Approve plan didn't go through", "The runner said: …" whole, when it was pressed, "Nothing changed. Press again."
- the grey line no longer repeats the reason while the proposal is open; an approved or rejected one keeps its "The runner said: …"
- while the owner's message waits for the lead, "Being revised" shows and the plate doesn't
- on an open page, a press the runner then refuses shows the plate and the buttons, and one it approves shows "Approved", without the owner reloading
- at 390 px wide a long reason wraps and nothing is cut, and the buttons can still be reached
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 2
```
