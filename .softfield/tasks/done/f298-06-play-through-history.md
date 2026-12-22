---
id: f298-06-play-through-history
milestone: f298-after-the-queue-page-i-want
difficulty: 4
depends_on: [f298-03-start-plate]
files:
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
area: factory
---

## Goal
Stretch: a Play bar on the History page steps through the stretch's jobs oldest first, one at a time, opening the chapter each is in and ringing it.

## Context
- The picture to build: `.softfield/cards/f298-mockup/history.html` (Proposed, the Play bar and its behaviour; try it there).
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D5.
- Follow the floor's replay bar for its look and controls (`#replay` in `factory_dashboard/templates/overview.html`: Play, ◀ ▶, the speed select).
- The ring is the new token `--now-ring` at the top of `factory_dashboard/static/dashboard.css` (ink, never a status colour).

## Done when
- The History page shows a Play bar with Play, ◀, ▶ and the speed choices; each job line carries its start time for the order.
- Play moves the ring from job to job, oldest first, at the chosen speed, opening a folded chapter and keeping the ringed job in view; it stops at the newest; Play again pauses. ◀ and ▶ step one job and stop playing.
- A readout under the bar says "Step N of M", the time, the card and the job's line.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2255
gate_failures: []
tokens: 2390664
```
