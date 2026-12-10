---
id: f180-08-weekly-report-suggests
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: [f180-06-memory-page, f59-02-reports-page, f59-03-weekly-report-job, f180-16-briefs-name-the-real-scopes]
agent: lead
files:
  - runner/prompts.py
  - factory_dashboard/reports.py
  - tests/runner/test_prompts.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/runner/test_prompts.py
  - tests/factory_dashboard/test_reports.py
---

### Goal
The weekly report also suggests changes to the memory itself, and the Reports page draws its suggestions as memory plates.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` items 2, 4 and 7, and `.softfield/cards/f59-periodic-review-of-the-factory.md` D5 to D7. Write the tests first.
- The report's brief is `REPORT` in `runner/prompts.py` (f59-03). Give it each memory file's path, scope and word count against its budget (from `memory.files` in runner/memory.py, which f180-06 adds), and ask for a section "Memory": Remember, Forget and Change lines (D1 of `.softfield/cards/f180-how-does-one-mould-their-taste.md`). It should merge repeats under `## Remembered`, update stale lines, drop lines a check now covers, and suggest cuts for a file past its budget. At most eight lines, and none when nothing is worth it.
- The Reports page (f59-02, `factory_dashboard/reports.py`) draws a memory line with the memory plate helper in `factory_dashboard/milestones.py` (f180-04), not as an idea's quote.

### Done when
- `REPORT` lists every memory file with its word count and budget, and asks for the Memory section in the line form
- a report file holding a `> Change (you): … → …` line (the scopes are `you`, `engineering` or a project's name; `everywhere` is refused by `memory.target`) shows it as a memory plate on its week, and in the Memory page's Waiting for you
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
