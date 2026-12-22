---
id: f336-02-the-runner-plants-missed-steps
milestone: f336-when-a-project-is-set-up
difficulty: 5
depends_on: [f336-01-doctor-names-later-steps]
files:
  - runner/session.py
  - runner/setup.py
  - runner/requests.py
tests:
  - tests/runner/test_session.py
agent: lead
area: factory
---

## Goal
When a project already in the factory lacks a step of `LATER_STEPS`, the runner plants one card on its board saying what is missing, asks the lead to plan it, and never offers the same step to that project again.

## Context
- `.softfield/cards/f336-when-a-project-is-set-up.md`, Decision D3: when, how, and the card's note.
- `runner/session.py`: where `sync_cards` runs at a session's start; the check goes beside it.
- `runner/requests.py`: `_plant`, the card writing and commit to reuse (factor the part that writes and commits a card out of it rather than copying it); `runner/planner.py`: `seed_card` and its `note`.
- `runner/setup.py`: `plan_first_card`, the worked example of asking the lead to plan a card; `LATER_STEPS` (f336-01).
- `runner/metrics.py`: `once`, the `once_steps` table (F55 D3). Name each record `setup <project> <step>`.
- The card's title: "Set up what the factory added since: " and the steps' plain lines joined; its notes list each step with its ADR and its `runner/instructions/bootstrap.md` step, so the lead can plan it without this card.

## Done when
- A project missing `[shots]` gets one card at the session's start, committed on its main, with the runner's note, and its thread asks the lead to plan it; a project missing both steps gets one card naming both.
- The next session plants nothing for it, even after the card is removed or done; a step added to `LATER_STEPS` later is offered on its own card.
- A project with every step set up gets nothing; forgotten and archived projects are skipped.
- A failure to plant (a dirty main, a git error) is logged and leaves the step unrecorded, so a later session tries again; it never stops the session.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
