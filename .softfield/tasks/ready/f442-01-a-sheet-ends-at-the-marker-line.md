---
id: f442-01-a-sheet-ends-at-the-marker-line
milestone: f442-about-235-reviewed-cards-show-the
area: factory
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/report.py
  - runner/milestone.py
  - factory_dashboard/sheet.py
  - tests/runner/test_report.py
  - tests/runner/test_milestone.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/runner/test_report.py
  - tests/runner/test_milestone.py
  - tests/factory_dashboard/test_sheet.py
---

### Goal
A review's sheet ends where the runner's numbers block starts, and a review that only quotes the block's markers in a sentence loses nothing.

### Context
D1 and D2 in `.softfield/cards/f442-about-235-reviewed-cards-show-the.md`. `runner/` is protected: tests first.
- `before_report(text: str) -> str` goes in `runner/report.py`, beside `REPORT_START` and `REPORT_END`: the text above the first line that holds only a marker (either one), its end stripped; the whole text when there is none.
- `signoff_sections` in `runner/milestone.py` applies it to each section's body, in the heading form and in the numbered-list form.
- `with_report` in `runner/report.py` finds its two markers by the same rule: today it takes the first marker anywhere, a quoted one too.
- `stored_sheet` in `factory_dashboard/sheet.py` cuts with `split(REPORT_START)`, which takes a quoted marker for the block. It calls `before_report` instead for now; f442-02 removes the call.
- The real case is `.softfield/reviews/f301-the-what-it-s-about-section.md`: its first idea under What next quotes both markers, and the ideas after it are lost on the pages. Tests write their own text in that shape, never read that file.
- No migration: `sync_cards` in `runner/session.py` stores every review's sheet again at each session start.

### Done when
- new tests in `tests/runner/test_milestone.py`: the last section is read without the marker lines, with an empty block and with a filled one, in both forms of the sheet; a What next whose first quoted line names both markers mid-sentence is read whole
- a new test in `tests/runner/test_report.py`: `with_report` on a review that quotes both markers in a sentence above the real block keeps the sentence and replaces the block
- a new test in `tests/factory_dashboard/test_sheet.py`: a stored sheet whose first idea quotes both markers draws that idea whole and the ideas after it, on the thread and on the card's page
- `test_the_runners_report_markers_never_show` still passes unchanged
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)
