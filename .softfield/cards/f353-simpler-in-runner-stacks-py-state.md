# Milestone F353: One `_ps` helper for runner/stacks.py's three `docker compose ps` calls

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-05.

## Notes
Simpler: in `runner/stacks.py`, `state`, `_busy_state` and `_is_running` each run and parse `docker compose ps` themselves; one `_ps(stack)` helper would save about 12 lines. From F284's review.
