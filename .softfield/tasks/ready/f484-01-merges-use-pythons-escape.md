---
id: f484-01-merges-use-pythons-escape
milestone: f484-clean-ups-from-reviews-21
agent: developer
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/merges.py
  - tests/factory_dashboard/test_merges.py
tests:
  - tests/factory_dashboard/test_merges.py
---

### Goal
The dashboard's merge links escape text with Python's own `html.escape` instead of a copy written by hand.

### Context
D1 in `.softfield/cards/f484-clean-ups-from-reviews-21.md`. All the code is in `factory_dashboard/merges.py`, lines 159 to 215.
- Remove `_escape`. Add `from html import escape` at the top and call `escape(…)` where `_escape(…)` was, in `_named` and `_text_with_links`. Keep its default quoting: the text also goes inside `title="…"`.
- `html.escape` also turns `'` into `&#x27;`, six letters for one. So in `_named`, cut the title first and escape it after: `escape(title[:_SAID_LEN])`, not `escape(title)[:_SAID_LEN]`.
- The new test goes beside `test_a_name_the_lead_wrote_is_never_shown_twice`, near line 709 of `tests/factory_dashboard/test_merges.py`. It builds its own `Names(titles={"f33": "It's a page of its own"})`, strips the tags as that test does, then reads the text through `unescape` from `html`.

### Done when
- `_escape` is gone from `factory_dashboard/merges.py`, and no `.replace("&", "&amp;")` is left there
- a new test: "F33, It's a page of its own, is done" reads the same, its name shown once
- the same test: "F33, It's a start" reads "F33, It's a page of its own, It's a start", as it does today
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
