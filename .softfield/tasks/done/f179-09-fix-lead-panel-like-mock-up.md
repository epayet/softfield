---
id: f179-09-fix-lead-panel-like-mock-up
milestone: f179-how-is-sonnet-doing-as-an
difficulty: 4
depends_on: []
files:
- factory_dashboard/agents.py
- factory_dashboard/templates/agents.html
- factory_dashboard/static/dashboard.css
tests:
- tests/factory_dashboard/test_agents.py
finding: f179-how-is-sonnet-doing-as-an-F2
---

### Goal
The Agents page's "Lead tickets, by model" panel says what its mock-up says: who saved how much, the two bars from the left, and the review findings per model.

### Context
- The mock-up is `.softfield/cards/f179-mockup/agents-lead-tickets.html`, the first panel of its "Proposed" version. Copy its layout and words, with the page's own numbers.
- The panel is `<section id="lead">` in `factory_dashboard/templates/agents.html`; its numbers come from `lead_split_data` in `factory_dashboard/agents.py`, one `LeadRow` (`factory_dashboard/queries.py`) per agent and band. `LeadRow` already has `reviewed`, `should_fix` and `blocking`: don't change the query.
- Its styles are the `.panel.lead` rules in `factory_dashboard/static/dashboard.css`. Today `.bar` centres its fill, so Sonnet's bar floats in the middle under Opus's.
- Keep the class names `bar opus`, `bar sonnet`, `fill` and `label`: the browser tests find them. Use only the colour tokens the panel uses today.
- The tests use `lead_client`, in `tests/factory_dashboard/test_agents.py`. Its page has Sonnet at $0.50 for one ticket, Opus would have $3.00, $2.50 saved (83% less). `test_lead_panel_shows_with_non_opus_lead_ticket` looks for 3.00 and 2.50 in Sonnet's table row: they move to the readout and the bars, so change it to say so.

### Done when
- the readout says "$2.50 saved by Sonnet" and, beside it, a sentence with Sonnet's number of tickets, what they cost, what Opus would have spent on them and "83% less"; when Sonnet cost more than Opus would have, it says "% more"
- each bar is one line: its label on the left ("Opus would have", "Sonnet spent"), the bar, its dollars on the right; both fills start at the same left edge (a browser test at 1280 px compares their left edges), and Sonnet's is still 17% of Opus's
- the table's columns are Model, Tickets (the band), Merged ("1 of 1"), First time, Step-ups, $ each (the row's dollars over its tickets), Reviewed, Should-fix per 10 (should-fix findings per 10 reviewed tickets, one decimal, "–" when none is reviewed) and Blocking
- a row of `claude-opus` shows "–" for Step-ups
- a test adds a should-fix finding on the Sonnet ticket and reads 10.0 in its row, in the Should-fix per 10 column
- the line under the table says what First time, Step-ups and Should-fix per 10 mean, in the mock-up's words
- at 390 px the readout's sentence goes under the amount, both bars and their dollars are visible, and the page doesn't scroll sideways
- `.panel.lead` rules that nothing uses any more are gone, and so is the second `.panel.lead .scroll` rule
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 571
gate_failures: []
tokens: 19861
```
