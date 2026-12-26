---
id: f445-06-replan-before-the-requests
agent: lead
milestone: f445-split-the-three-runner-modules-over
difficulty: 3
depends_on: [f445-05-live-update-moves-to-self-update]
files:
  - .softfield/cards/f445-split-the-three-runner-modules-over.md
  - runner/requests.py
  - runner/pick.py
  - runner/runs.py
  - .softfield/tasks/ready/f445-07-threads-own-module.md
  - .softfield/tasks/ready/f445-08-board-own-module.md
  - .softfield/tasks/ready/f445-09-approvals-own-module.md
  - .softfield/tasks/ready/f445-10-planting-own-module.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
The four moves left, out of `runner/requests.py`, fit what the first five built and what other cards changed meanwhile: their function lists, files and patch targets are checked, fixed where wrong, and what was found is logged in the card doc (ADR 16 item 7).

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md`, the five commits of this card (`git log --stat --grep=f445-`), then `runner/requests.py` as it stands.
- For each of the four tickets: is every function its Context names still in `runner/requests.py`? Does one added since belong to its module? Does a function it moves call one that stays, so the new module would import `runner/requests.py`? By D3 that one goes down too.
- Are its `files:` the modules and tests that import the names it moves (Grep `runner/`, `factory_dashboard/` and `tests/`)? Is its `max_diff` at least twice the lines it moves, plus its tests?
- Write in D1 the sizes the first five landed at; change a Decision only to match what was built, and say why.
- Change only docs and tickets: no code. Log it under `## Replan (f445-06)` in the card doc, one line a ticket, as `.softfield/cards/f290-runner-loop-py-is-6-500.md` does under its Replan.

### Done when
- every `def` and `class` the four tickets name sits where their Context says
- `## Replan (f445-06)` in the card doc lists each ticket checked and what changed, or "unchanged"
- `tests/runner/test_tasks.py` passes, so every ready ticket passes pre-flight
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
