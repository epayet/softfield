---
id: f353-01-one-ps-helper
milestone: f353-simpler-in-runner-stacks-py-state
difficulty: 1
depends_on: []
files:
  - runner/stacks.py
tests:
  - tests/runner/test_stacks.py
agent: lead
area: factory
---

## Goal
In `runner/stacks.py`, `state`, `_busy_state` and `_is_running` each run `docker compose ps --all --format json` and parse it with `_containers` themselves. Give them one helper, `_ps(stack)`, so the command and its parsing live in one place. Behaviour doesn't change.

## Context
- `runner/stacks.py`: `_is_running`, `_busy_state`, `state`, and `_containers` (the parser, which raises `ValueError` on unreadable output).
- Decisions D1 and D2 in `.softfield/cards/f353-simpler-in-runner-stacks-py-state.md` fix the helper's shape.
- `tests/runner/test_stacks.py`: the `docker` fixture and `_ps(...)` already fake `ps` output; the existing state, update and follow-main tests cover the three callers.

## Done when
- `_ps(stack) -> list[dict[str, Any]]` is the only place in `runner/stacks.py` that runs `ps`: it returns the containers, and raises `StackError` whose message is the reason when Docker fails (the last lines of its error or output, as `state` shows today) or prints something unreadable ("docker compose ps printed something unreadable").
- `state` returns `NO_DOCKER` with that message as its detail; `_is_running` returns False and `_busy_state` leaves the port empty on the error, as today.
- `_is_running` and `state`'s `up` share one small `_up(containers)` check of "running" or "restarting".
- A test calls `_ps` directly: a failing `ps` and an unreadable one each raise `StackError` with the reason; a good one returns the containers.
- The listed `tests:` pass; no other test changes, and the file is shorter than before.
