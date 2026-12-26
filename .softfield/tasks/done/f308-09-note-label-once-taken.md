---
id: f308-09-note-label-once-taken
milestone: f308-when-an-adr-is-being-sent
area: factory
difficulty: 1
depends_on: [f308-03-add-a-note-while-it-waits]
files:
  - factory_dashboard/templates/proposal.html
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_proposal.py
finding: f308-when-an-adr-is-being-sent-C1-1
---

### Goal
Once the lead has a send-back, the "Add a note" box on the review page no longer says the note goes in the same reply.

### Context
- The box is `#add-note` in `factory_dashboard/templates/proposal.html`. Its plate already has two wordings, chosen by `standing.sent.taken`: "the lead reads it with this" before the runner takes the send-back, "after this reply" once it has.
- Its label has one wording for both: "Anything you forgot? It goes with this send-back, in the same reply." Once taken, that is false and contradicts the plate above it: the lead is already writing, and reads the note after that reply.
- The thread page's box says it right for that state: "Add a note · the lead reads it after this reply" (`#reply` in `factory_dashboard/templates/thread.html`).
- `test_a_sent_back_proposal_has_an_add_a_note_box` in `tests/factory_dashboard/test_proposal.py` runs for both states and asserts the one label in both: give each state its own expected label.

### Done when
- while the send-back is on its way, the label reads as today
- once the runner has taken it, the label reads "Anything you forgot? The lead reads it after this reply.", and "in the same reply" is nowhere in the form
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 401
gate_failures: []
tokens: 113129
```
