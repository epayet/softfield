# Milestone F484: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F37 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `_escape` in `factory_dashboard/merges.py` escapes text by hand, which Python's own `html.escape` does; use that, about 5 lines less. From F37's review.
