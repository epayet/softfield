# F353: One `_ps` helper for runner/stacks.py's three `docker compose ps` calls

The planning thread behind F353's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 14:33

> Simpler: in `runner/stacks.py`, `state`, `_busy_state` and `_is_running` each run and parse `docker compose ps` themselves; one `_ps(stack)` helper would save about 12 lines. From F284's review.

## The lead, 2026-12-07 20:22

> I checked the code: all three functions do run and parse `ps` separately, and both `_is_running` and `state` repeat the same "running or restarting" check. The plan is one lead ticket. It's a lead ticket because `runner/` is protected. Mine passed `softfield check-tickets`. The two problems the check printed are in older F9 drafts, not this card.
>
> 1. **Worth doing, as one lead ticket**: I read the code and you're right: `state`, `_busy_state` and `_is_running` in `runner/stacks.py` each run `docker compose ps --all --format json` and parse it themselves. `_is_running` and `state` also both check for "running or restarting" on their own. `runner/` is protected, so the lead builds it (about 33 minutes, the usual ticket time).
>    Action: Ticket f353-01-one-ps-helper.
> 2. **How the helper reports a failure**: `state` must still say why Docker failed (Docker's own error, or "printed something unreadable"). The other two callers just fall back quietly. So `_ps(stack)` returns the containers, and raises the existing `StackError` with that reason when Docker fails. `state` shows the reason; the other two ignore it as they do today. This adds no new kind of error and nothing to remove later.
>    Action: Written as D1 and D2 in the card doc.
> 3. **Same file as F295, the runner's Forget reads its own list of states**: F295's ready ticket f295-01-one-up-set adds `UP` near the top of `runner/stacks.py`. This ticket changes the bottom of the file, so the two don't conflict and can run in either order.
>    Action: Nothing.
> 4. **No mock-up**: This is an internal refactor and nothing on screen changes.
>    Action: Nothing.
>
> Proposals:
> - F353: one `_ps` helper in runner/stacks.py (plan)
