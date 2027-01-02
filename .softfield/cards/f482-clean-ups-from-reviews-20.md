# Milestone F482: Clean-ups from reviews: blocked ticket tests, planner prompt tests

> **State:** idea · **Origin:** review · **From:** F457 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: in `tests/factory_dashboard/test_blocked.py` and `tests/factory_dashboard/test_tickets.py`, about ten older tests write a blocked ticket's rows by hand; let them use `_blocked_with_a_fix` and `_changed_nothing`, which do it already, about 120 lines less. From F457's review.
- Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` writes the "lead tickets wait until about …" plate out twice, word for word, for a week at its limit; test `wp.limit` once instead, about 2 lines less and one place to change. From F476's review.
- Simpler: in `tests/runner/test_prompts.py`, about ten tests each spell out the same pair of planner prompts and the same `format` call with dummy values; share one list of the two prompts and one small helper that fills them in, about 20 lines less. From F25's review.
