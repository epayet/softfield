---
id: f298-11-the-reasons-fold
milestone: f298-after-the-queue-page-i-want
difficulty: 4
depends_on: [f298-10-newest-first-inside-a-card]
files:
  - factory_dashboard/templates/history.html
  - factory_dashboard/history.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
agent: lead
area: factory
---

## Goal
On the History page a ticket shows its name, its goal and its job lines; "When it was picked" and every reason are in one fold under them, closed until the owner taps it.

## Context
- Read D10 in `.softfield/cards/f298-after-the-queue-page-i-want.md`. The picture is the Proposed side of `.softfield/cards/f298-mockup/newest-first.html` (`.fold`, `.reasons`); its paces and the two key lines are the next ticket.
- Today `factory_dashboard/templates/history.html` always shows the plate (`<div class="start">`), and under each job its "queued: …" and "why <agent>: …" lines (`.route`).
- A ticket whose jobs span two chapters has its plate on its oldest block only (`_add_plates` in `factory_dashboard/history.py`); its other blocks have reasons and no plate.
- `picked_why` also stores a `sentence`, what drove the factory's order at that pick ("Over pace: developers first, the lead when nothing else can"). `_plate` in `factory_dashboard/history.py` drops it.
- The docstring at the top of `factory_dashboard/history.py` still says "Inside, jobs run oldest first under their ticket": since f298-10 that is the data's order only, and the page draws them newest first.
- The page's script reads a job's `.at` and `.line` for the Play bar's words; the reasons are in neither.

## Done when
- Every block with a plate ends with a closed `<details>` whose line reads "When it was picked · 23:10"; opened, it holds the meters, "Why then: …", "The order then: <the sentence>", "Passed over: …" when lines waited, then the reasons.
- "The order then" is left out when the pick has no stored sentence; "Why then: not recorded then" stays as it is.
- The reasons are one line a job, newest first, each starting with the job's role: "attempt 2 · why qwen3.6-35b-a3b: …", "review · queued: its tickets are done · why Opus: …". A job with neither has no line. Nothing under a job line shows them any more, and the `.route` styles go.
- A block with reasons and no plate ends with the same fold, its line reading "Why this agent"; a block with neither has no fold.
- A browser test at 390 px: no meter and no reason is visible when the page opens, a tap on one fold shows its own only, and Play leaves the folds as they are.
- The fold's line can be tapped comfortably on a phone (at least 36 px high), and the page fits 390 and 1280 px with every fold open.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
