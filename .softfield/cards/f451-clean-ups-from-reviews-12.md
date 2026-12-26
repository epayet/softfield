# Milestone F451: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F420 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: `lead_split` in `factory_dashboard/queries.py` asks the database for each ticket's jobs several times over; read them once with `_by_ticket` and work from that, about 20 lines less. From F420's review.
