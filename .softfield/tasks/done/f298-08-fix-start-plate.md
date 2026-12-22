---
id: f298-08-fix-start-plate
milestone: f298-after-the-queue-page-i-want
difficulty: 5
depends_on: []
files:
  - factory_dashboard/history.py
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
finding: f298-after-the-queue-page-i-want-F1
area: factory
---

## Goal
On the History page every ticket's first job of the stretch carries its start plate, with Claude's two meters, Copilot's month, and "Why then" even when no reason was recorded.

## Context
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D3, and the "When it was picked" plates in `.softfield/cards/f298-mockup/history.html`.
- `factory_dashboard/templates/history.html` draws the plate only under `{% if loop.first %}`, the first block of each chapter. On the real page, F59's chapter of 9 tickets has one plate, and the reasons stored for f298-03, f298-05 and f298-06 show nowhere. A ticket can have blocks in two chapters: only its oldest block in the stretch gets the plate. A block with no ticket (a review, a checkpoint, a planner reply) gets its own.
- `Block.start_plate` in `factory_dashboard/history.py` reads only `claude-%` agents, so Copilot's month never shows; returns None when there is no reading, which drops the reason too; and leaves `why` None when `picked_why` is NULL.
- A reading whose `resets_at` is at or before the job's start is out of date: on the real page a job at 20:58 shows a week at 100% that had reset at 16:00. Leave that window out.
- The page names windows "five-hour" and "seven-day", and prints the week's reset as a bare "resets 16:00" with no day.
- `factory_dashboard/templates/_partials/allowance_bar.html` holds the macro `allowance_bar` that draws the Overview's meter and picks its colour from `value` and `mark`; `FIVE_HOUR_MARK` and `WEEK_MARK` are defined in `factory_dashboard/overview.py`. The macro also reads `ahead` and `mark_label` (None is fine).
- What the runner really stores in `picked_why` is `{"sentence": "Your board's order, the lead and developers alike", "reason": "place 2, developer ticket", "passed": []}`; the test night's reason copies the job's `routing_reason` instead. Use the real shape there.
- The plate's styles in `factory_dashboard/static/dashboard.css` start at `.start {`, outside `.history-page`.

## Done when
- With a chapter of two tickets, each has its own plate, at its own first job's time; a ticket whose jobs span two chapters has one plate, in the older chapter; a review's block has its own.
- The meters read "Claude 5-hour" ("42% · resets 05:20"), "Claude week" (no reset time) and "Copilot month", in that order; a window with no reading before the start, or whose reading had reset by then, is left out.
- The meters are drawn by `allowance_bar` with the Overview's marks, so a week past its mark is yellow and one above 95% is red; the 70 written in the template and the `.start .meter > .past` rule go.
- Every plate says "Why then:" with the stored reason, or "Why then: not recorded then"; it shows with no meters when there is no reading.
- Lines that waited read "Passed over: f8-02-thing (waits for f8-01-other), …", each with its project's name when it is another project's; a test stores a `picked_why` with two such lines.
- The plates are part of what a `Block` holds: `Chapter` has no `_start_plates` list matched by index, and the styles sit under `.history-page`.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2472
gate_failures: []
tokens: 5575199
```
