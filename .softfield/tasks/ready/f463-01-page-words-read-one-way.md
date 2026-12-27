---
id: f463-01-page-words-read-one-way
milestone: f463-clean-ups-from-reviews-14
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_overview.py
---

### Goal
The tests of the Overview and of the allowance meters turn HTML into its words with one function, `row_text`.

### Context
D1 in `.softfield/cards/f463-clean-ups-from-reviews-14.md`. `def row_text` in `tests/factory_dashboard/test_overview.py` stays where it is; `tests/factory_dashboard/test_meters.py` imports it already. Both files are long: search them for `re.sub(r"<[^>]+>"` and go to each match, don't read them whole.
- In `tests/factory_dashboard/test_meters.py`, `def _words` is the same function: delete it, and its callers call `row_text`.
- In both files, each `" ".join(re.sub(r"<[^>]+>", " ", X).split())` becomes `row_text(X)`: about 15 in the meters' tests, and four in the Overview's (in `def section`, `def _line_stops`, `def desk_plate` and the test that looks for "priority").
- **Leave these two in `tests/factory_dashboard/test_meters.py`, they do something else:** the one that replaces a tag with `""`, not a space (the "Over pace: no milestone reading until about" assertion), and the "on until " status, which only strips its ends.
- `row_text` also turns `&#39;` into `'`. No assertion in either file looks for such a code, so none changes.

### Done when
- `_words` is gone from `tests/factory_dashboard/test_meters.py`
- in `tests/factory_dashboard/test_overview.py`, tags are replaced by a space in `row_text` only; in `tests/factory_dashboard/test_meters.py`, only in the "on until " status
- every test is still there, and what each asserts is unchanged
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
