---
id: f419-04-fix-away-card-lines-as-text
milestone: f419-clean-ups-from-reviews-3
area: factory
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_overview.py
finding: f419-clean-ups-from-reviews-3-C1
---

### Goal
`_away_cardlines` returns each away card line as text, so no test that calls it strips tags itself.

### Context
All in `tests/factory_dashboard/test_overview.py`, a long file: go to the places by name.
- `def _away_cardlines` returns raw HTML today, so each of its five callers still copies an `unescape(re.sub(...))` line on `cardlines[0]`.
- `def row_text`, just above it, already strips tags, unescapes and joins the spaces: use it in the helper.
- The callers are the five tests that call `_away_cardlines`. Their `len(cardlines) == 1` check stays, as it is or as `[line] = _away_cardlines(html)`.
- **Change only the helper and the lines that build `cardline_text`: every assertion on the line's words stays as it is.**

### Done when
- the helper returns the text of each card line, and its docstring says so
- none of the five tests calls `re.sub` or `unescape` on a card line
- each of the five still fails when the panel has no card line or two, and checks the same words, the "not in" ones included
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 490
gate_failures: []
tokens: 244901
```
