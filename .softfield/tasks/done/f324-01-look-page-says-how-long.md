---
id: f324-01-look-page-says-how-long
milestone: f324-the-planning-page-for-softfield-is
agent: lead
difficulty: 2
depends_on: []
commands: [softfield look]
files:
  - runner/look.py
  - tests/runner/test_look.py
  - .softfield/cards/f324-the-planning-page-for-softfield-is.md
tests:
  - tests/runner/test_look.py
---

### Goal
`softfield look page` says how long the dashboard took to answer, and the card records how slow the Planning page is today.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` ("What happens today", D1).
- `runner/look.py`, `page`: time the `client.get` call alone (`time.perf_counter`), and end the output with one line `(answered in 1.23 s)`, two decimals, after any cut line. A JSON answer gets the line too.
- Then measure on the live database, each address three times, and keep the lowest: `/planning?project=softfield`, `/planning?project=coucou`, `/planning/f324?project=softfield`, `/board?project=softfield`, `/board?project=coucou`, `/tickets?project=softfield` (a light page: what is left is mostly the top bar), `/live?project=softfield`, `/?project=softfield`.
- The card's `## Measured before` section holds rough figures from 2026-12-24. Add yours under it as a second table, with the date, whether a job was running, and which of f324-02, f324-03 and f324-05 were merged by then (`git log`): the developers' tickets don't wait for this one, so some may be.

### Done when
- `softfield look page` ends with the answer's time, and a test shows it on a page and on a JSON answer
- the card's `## Measured before` section has the second table, with the eight figures and the tickets merged by then
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
