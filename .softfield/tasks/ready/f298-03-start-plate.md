---
id: f298-03-start-plate
milestone: f298-after-the-queue-page-i-want
difficulty: 5
depends_on: [f298-01-the-runner-records-why-it-picked, f298-02-history-page]
files:
  - factory_dashboard/history.py
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
area: factory
---

## Goal
On the History page, each ticket opens with its start plate: the agents' meters when its first job started, and why the runner picked it then.

## Context
- The picture to build: `.softfield/cards/f298-mockup/history.html` (Proposed, the "When it was picked" plates).
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D3 and D4.
- The readings: `usage_events` rows of kind `reading` (`agent`, `at`, `window`, `value`, `resets_at`); for Claude take the last reading at or before the start from any `claude-*` agent, per window (`five_hour`, `seven_day`); Copilot's is `copilot-auto`'s `month`.
- Draw the meters with the Overview's meter classes in `factory_dashboard/static/dashboard.css` (`.meter`, `.under-mark`, `.past-mark`, `.nearly-out`), coloured as the Overview colours them.
- Why then: `jobs.picked_why` (JSON, ticket f298-01): its `reason`, then its `passed` lines as "Passed over: …".

## Done when
- A ticket's first job in the stretch shows Claude's 5-hour (with its reset time) and week readings and Copilot's month at that moment; a window with no reading before it is left out.
- The plate shows "Why then:" with the stored reason and, when lines waited above it, "Passed over:" naming each with its wait.
- A job with no `picked_why` shows "Why then: not recorded then"; a queued job's chapter (a review, a planner reply) shows its plate the same way.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
