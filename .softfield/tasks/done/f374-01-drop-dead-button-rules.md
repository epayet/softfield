---
id: f374-01-drop-dead-button-rules
milestone: f374-simpler-in-factory-dashboard-static-dashboard
difficulty: 1
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
Remove three button rules from the dashboard's stylesheet that nothing uses or that another rule already covers.

### Context
Read `.softfield/cards/f374-simpler-in-factory-dashboard-static-dashboard.md` (D1 to D3).
- In `factory_dashboard/static/dashboard.css`, delete the `.idea .btn.solid` and `.idea .btn.line` rules (the idea plate's block) and the `.btn.first:disabled` rule (the Approve first… block, F224 D5). Keep `.btn.first:disabled i` and every other rule as it is.
- The test to follow is `test_approve_first_is_disabled_while_the_cards_adr_waits` in `tests/factory_dashboard/test_proposal.py`: the same page, with ADR 20 not on main, so both Approve buttons are disabled. Use the `page` fixture and `open_page` as `test_approve_first_says_its_name_at_each_width` does, and open the `#approve-first` fold before reading the button's style.

### Done when
- on that page, the disabled `#approve-first-button` has the same computed `color`, `background-color` and `border-top-style` as the disabled `#approve-plan` (dashed, transparent, the muted colour), and its `i` stripe is not shown
- `dashboard.css` contains none of `.idea .btn.solid`, `.idea .btn.line` or a `.btn.first:disabled {` rule
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 1545
gate_failures: ['tests-fail-on-main']
tokens: 1769330
```
