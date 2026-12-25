---
id: f427-01-look-page-from
milestone: f427-softfield-look-page-stops-at-40
agent: lead
area: factory
difficulty: 2
depends_on: []
commands: [softfield look]
files:
  - runner/look.py
  - runner/cli.py
  - docs/workflow.md
tests:
  - tests/runner/test_look.py
---

### Goal
`softfield look page <address> --from <words or number>` starts a long page at a heading or a position, and a page that was cut says how to go on.

### Context
Read D1 to D4 in `.softfield/cards/f427-softfield-look-page-stops-at-40.md`.
- The change goes in `page` in `runner/look.py` (the cut at `MAX_PAGE`), with the option on the `page` parser in `runner/cli.py`. `from` is a Python keyword: give the option another `dest`.
- Positions count characters of the printed text (or of the JSON as is), from 0. The `(answered in … s)` line stays last.
- `test_page_cuts_a_long_page_and_says_so` in `tests/runner/test_look.py` holds the old cut line: change it to D2's words.
- Update the `softfield look page` bullet in `docs/workflow.md` and the module's docstring in `runner/look.py`.

### Done when
- with `MAX_PAGE` made small, a page's first look ends with `(cut: characters 0 to N of T; go on with --from N)`, and following each `--from` to the end gives back the whole text, nothing missing or repeated
- the last of those looks ends with `(characters N to T of T)`, then the time line; a page printed whole has no such line
- `--from "<words>"` starts at the first line that is exactly those words, whatever their case, even when an earlier line only begins with them; with no exact line, at the first line that begins with them
- a number works on a JSON address too
- words found on no line, empty words, and a number at or past the end each exit non-zero with one plain line; the one for a number says how long the page is
- `cli.main(["look", "page", "/planning", "--from", …])` works with words and with a number
- on the live dashboard, `softfield look page /memory --from "Known range"` starts at that heading
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
