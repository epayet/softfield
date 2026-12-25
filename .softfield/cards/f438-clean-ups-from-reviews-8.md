# Milestone F438: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: `_where` in `runner/memory.py` and `home_path` in `runner/requests.py` are the same function; keep one and call it from both, about 6 lines less. From F401's review.
