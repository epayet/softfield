---
id: f432-01-remove-the-checkpoint-shadow
milestone: f432-clean-ups-from-reviews-7
area: factory
agent: lead
difficulty: 3
refactor: true
depends_on: []
files:
  - runner/review_job.py
  - runner/prompts.py
  - docs/workflow.md
  - tests/runner/test_loop.py
  - tests/runner/test_review_job.py
  - tests/runner/test_session.py
  - tests/runner/test_console.py
  - tests/runner/test_config.py
  - tests/fixtures/softfield-machine.toml
tests:
  - tests/runner/test_review_job.py
  - tests/runner/test_loop.py
  - tests/runner/test_session.py
  - tests/runner/test_console.py
  - tests/runner/test_config.py
---

### Goal
The checkpoint's shadow, a review job that ran once and is off, is gone from the runner; every other read-only review works as before.

### Context
"What I found" and D1 to D3 in `.softfield/cards/f432-clean-ups-from-reviews-7.md`.
- In `runner/review_job.py`, remove `def shadow_checkpoint`, `def _shadow`, `SHADOW`, the call at the end of `def checkpoint`, and what is then unused.
- **The rest of that section is shared and stays:** `_FENCED_JSON`, `_answer_json`, `_merge_files` (`runner/bench.py` imports it) and `_read_only_review`. `SHADOW_NOTE_MAX` becomes `NOTE_MAX`. The section's heading, the module's docstring and `_merge_files`'s stop naming a shadow.
- `CHECKPOINT_SHADOW` in `runner/prompts.py` stays, name and text: the bench replays checkpoints with it. Only the comment above it changes, to say so; `docs/workflow.md` line 165 says "the checkpoint shadow's prompt" and follows.
- In `tests/runner/test_loop.py`, the three shadow tests go, with `_shadowed`, `_checkpoint_changes` and `_fake_copilot`'s `act`. `COPILOT`, `COPILOT_RESETS` and `_fake_copilot` stay; `SHADOW_FINDING` becomes `COPILOT_FINDING`, there and in `tests/runner/test_review_job.py`.
- `tests/fixtures/softfield-machine.toml` loses the role and its comments' mentions, and `tests/runner/test_config.py` its line. `tests/runner/test_console.py` loses the shadow's case and keeps the stand-in's. `tests/runner/test_session.py` only names its review "a shadow": rename it.
- Leave `factory_dashboard/history.py`, `factory_dashboard/line.py` and `runner/backfill.py` alone: they name the job of 2 October.

### Done when
- "shadow" appears in `runner/review_job.py` nowhere, and in `runner/prompts.py` only as `CHECKPOINT_SHADOW`
- a new test in `tests/runner/test_review_job.py`, on a pre-review: one refused leaves a job with outcome `refused`, the answer's text as its note and one `refusal` usage event for `copilot-auto`; one that fails leaves `failed`, its note and no such event; and one that passes with a month's reading keeps that reading. It passes on main too
- the tests that stay keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
