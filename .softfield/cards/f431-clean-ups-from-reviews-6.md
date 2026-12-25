# Milestone F431: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: in `factory_dashboard/overview.py`, `_agent_allowances` counts Copilot's runs with two near-identical queries and `RAN_SINCE` is never used; keep one query and one wording, about 10 lines less. From F89's review.
