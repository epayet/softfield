# Milestone F482: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F457 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: in `tests/factory_dashboard/test_blocked.py` and `tests/factory_dashboard/test_tickets.py`, about ten older tests write a blocked ticket's rows by hand; let them use `_blocked_with_a_fix` and `_changed_nothing`, which do it already, about 120 lines less. From F457's review.
