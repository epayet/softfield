---
id: f59-12-shorter-report
milestone: f59-periodic-review-of-the-factory
difficulty: 4
depends_on: [f59-10-each-project-panel]
agent: lead
files:
  - runner/prompts.py
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/dashboard.css
  - tests/runner/test_report.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/runner/test_report.py
  - tests/factory_dashboard/test_reports.py
---

### Goal
The weekly report reads in a minute: three lines in short first, then short bullets folded by section, under the title "The lead's report" (F59 D15).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, "The lead's report".
- The brief: `REPORT` in `runner/prompts.py`. Each scope's section becomes, in this order: `### In short` (at most three bullets, one sentence each, the week's verdict first); `### What changed` and `### What went wrong` (bullets only, at most six each, one line each, a number with the week before's in brackets: "130 merged (119)"); the ideas section and, in the whole factory's, Memory, as today. No paragraphs. About 300 words a scope, ideas and memory lines not counted. The `LAST_ATTEMPTS` comparison becomes one or two bullets under What changed.
- The page: `_page` and `read_blocks` in `factory_dashboard/reports.py`. In short shows open, each bullet on a plate edged in `--hazard` (as `.report-read .idea` is); every other `###` section except the ideas and Memory folds into a closed `<details>` whose summary is the heading and its count of bullets. A report written before this change, with no In short, shows as today.
- Rename the panel "The lead's read" to "The lead's report" in `factory_dashboard/templates/reports.html`.

### Done when
- `REPORT` asks for the sections above, in that order, with the limits above
- a report with In short shows its bullets open and its other sections folded with their counts; the ideas' plates and the memory plate show as before
- the week of 7 Dec's report, as written, still shows whole
- the panel is titled "The lead's report"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
