# Milestone F451: Clean-ups from reviews: lead tickets' numbers, Claude's week, the wait plate

> **State:** idea · **Origin:** review · **From:** F420 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: `lead_split` in `factory_dashboard/queries.py` asks the database for each ticket's jobs several times over; read them once with `_by_ticket` and work from that, about 20 lines less. From F420's review.
- Simpler: in `factory_dashboard/overview.py`, `claude_pace` builds Claude's week by hand (its reserve, its rests) where `claude_room` below it asks the runner's `_claude_windows_from`; read the state, the readings and the refusals once for both, about 8 lines less. From F437's review.
- Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` has the same "lead tickets wait until about" plate twice, and the second, for a week under its pace yet at its limit, can never show; drop it, 2 lines less. From F437's review.
