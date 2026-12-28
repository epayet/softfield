---
id: f456-01-report-ideas-name-the-report
milestone: f456-in-the-weekly-report-show-how
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/planner.py
  - runner/card_docs.py
  - factory_dashboard/card.py
  - factory_dashboard/plates.py
  - factory_dashboard/sheet.py
  - tests/runner/test_planner.py
  - tests/runner/test_card_docs.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_plates.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_card_docs.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_plates.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_reports.py
---

### Goal
A card planted from a weekly report's idea says the report suggested it, as a review's card does, instead of passing for the owner's own.

### Context
Read D8 in `.softfield/cards/f456-in-the-weekly-report-show-how.md`, and D1 to D3 in `.softfield/cards/f299-i-want-to-be-able-to-4.md`. Write the tests first.
- **The cause:** `def plant_origin` in `runner/planner.py` knows a review's idea (`f286/3`) and `projects`; a report's idea (`report-2026-12-14/1`) falls through to the owner.
- **The reader:** `def card` in `runner/card_docs.py` takes only the origins it lists.
- **The pages:** `def suggester` in `factory_dashboard/card.py` gives the name both the card's page and its thread show. `def idea_source` in `factory_dashboard/plates.py` already writes a report's name with its week: share it.
- **What goes:** `def _source_line` in `factory_dashboard/plates.py` adds "From the report of the week of …" to a report idea's words because no field said it. Plants already sent keep that sentence: `def _sent_words` must still read them.

### Done when
- planting `report-2026-12-14/1` writes `**Origin:** report · **From:** 2026-12-14 · **Edited:** no` in the card's header, and `yes` when the value says `edited: true`
- its page and its thread say the report of the week of 14 Dec suggested it, with no review link, where they said "Your note"
- a `from` that looks like a report's with a date that doesn't exist plants as the owner's, never refused
- a report's idea plants its own words only; a `Simpler:` line keeps its source
- a report idea planted before this change, with the added sentence, doesn't show as "your words"
- review, lead, Projects page and owner cards read as before
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
