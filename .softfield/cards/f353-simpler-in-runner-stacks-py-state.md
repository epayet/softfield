# Milestone F353: One `_ps` helper for runner/stacks.py's three `docker compose ps` calls

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F284 · **Edited:** no
> Planted by the owner on 2026-12-05.

## Notes
Simpler: in `runner/stacks.py`, `state`, `_busy_state` and `_is_running` each run and parse `docker compose ps` themselves; one `_ps(stack)` helper would save about 12 lines. From F284's review.

## Plan
One lead ticket (`runner/` is protected): `f353-01-one-ps-helper`. Nothing on screen changes, so no mock-up.

## Decisions
- **D1.** `_ps(stack) -> list[dict[str, Any]]` runs `docker compose ps --all --format json` and parses it with `_containers`. On a failed command or unreadable output it raises `StackError` with the reason a person reads (the last lines of Docker's error, or "docker compose ps printed something unreadable"). It uses the existing `StackError`; nothing new to remove.
- **D2.** `state` turns that error into `NO_DOCKER` with the message as detail; `_is_running` returns False; `_busy_state` leaves the port empty. A small `_up(containers)` holds the "running or restarting" check `_is_running` and `state` both make.
- **D3.** No behaviour changes: the existing tests stay as they are and pass.
