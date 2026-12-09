# F374 review: Drop three unused button rules from the dashboard stylesheet

- **Status:** done, signed off by the owner on 2026-12-09.

**Status:** review round 1 done. The review found 2 nits and fixed both itself; ready for sign-off.

### 1. What changed
- Nothing you can see. Three button rules left `dashboard.css`: two that no idea plate uses any more, and one for a switched-off Approve first… that the shared switched-off rule from F364 already covers.
- A switched-off Approve first… still looks like a switched-off Approve plan (grey, dashed, no stripe). A browser test now checks this.

### 2. How to test it yourself
1. On your phone, open a card's plan in Planning while its ADR still waits, and open Approve first…: its button is grey and dashed with no yellow stripe, like Approve plan above it.
2. Open a review's idea plate: Plant and ask the lead, Plant and build and Plant look as before.

### 3. Done when, as of now
- **Met:** the three rules are gone and `.btn.first:disabled i` stays (D1, D2).
- **Met:** a switched-off Approve first… still looks like a switched-off Approve plan; the test checks colour, background, dashed edge and the hidden stripe (D3). The live database has no plan waiting on an ADR, so this rests on the test.

### 5. Decisions made along the way
- **The test checks the look, not the file's text.** The developer's test also searched `dashboard.css` for the removed selectors; that would fail if a real rule of the same name came back for a good reason, and the look checks already cover it. *The review.*

### 6. What next
- Factory:
  > Simpler: in factory_dashboard/static/dashboard.css, cut `.idea .btn` down to `padding: 0 14px`, since `.btn` already sets its font, spacing, capitals, border, height and cursor, and update the F364 comment above `.btn:disabled` that mentions its `border: 0` (about 2 lines).

### 8. How the work went
- The first attempt at f374-01 failed on tests that were already red on main, which cost 13 minutes of the local model, not the ticket's fault.
- The developer's own fix ticket (f374-02) improved the test, but left the grep for removed selectors; the review dropped it.

### 9. What clogged the factory line
- 13 minutes on f374-01's first attempt, stopped by tests already failing on main. The fix: when the gate reports tests failing on main, retry at once against the repaired main rather than spend a model attempt.

<!-- runner report -->
<!-- /runner report -->
