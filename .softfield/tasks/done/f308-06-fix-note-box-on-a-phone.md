---
id: f308-06-fix-note-box-on-a-phone
milestone: f308-when-an-adr-is-being-sent
area: factory
difficulty: 2
depends_on: []
files:
- factory_dashboard/templates/proposal.html
- factory_dashboard/static/dashboard.css
tests:
- tests/factory_dashboard/test_proposal.py
finding: f308-when-an-adr-is-being-sent-C19-1
---

### Goal
The review page's whole-proposal note folds behind a "Note…" button, so Approve sits right under the count, and opened it is labelled and readable on a phone.

### Context
- The picture to build: `.softfield/cards/f308-mockup/note-fold.html` (Proposed).
- Read `.softfield/cards/f308-when-an-adr-is-being-sent.md`, D2 (as revised on 2026-12-01).
- `factory_dashboard/templates/proposal.html`: the note is `#proposal-note` in a `label.comment-box.change`, always open between `#review-count` and `#send-back`. Each key point's "Comment…" (`.change-btn` and the page script) is the pattern to follow for the button.
- `factory_dashboard/static/dashboard.css`, the phone `@media` block of the review dock (about line 983): the three `.comment-box.change` rules squeeze the box into the row, hide its label and set 10 px text with four `!important`s. They go.
- The finding this also fixes: on a phone the box had no visible label and 10 px text.

### Done when
- An open proposal's dock shows a plain "Note…" button after Approve first… and before Reject…, and no note box. Approve plan (or Accept ADR) follows the count directly.
- Tapping Note… opens the box on its own row, labelled "A note for the lead, on the whole proposal", and focuses it. Tapping again folds it and keeps the words. A folded note with words shows its button as "Note" with the mark in the mock-up, and Send back stays in Approve's place, labelled as today.
- A note restored from the tab after a reload opens its box, as today.
- At 390 px on `/planning/f6/proposals/plan`, the opened box shows its label above it, the textarea's computed font size is at least 16 px, and the page has no `layout_problems` (`tests/layout.py`).
- The phone rules for the note box carry no `!important`.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 3028
gate_failures: []
tokens: 7306828
```
