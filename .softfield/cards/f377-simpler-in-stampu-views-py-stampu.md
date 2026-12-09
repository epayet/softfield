# Milestone F377: A review's Simpler: line plants on the board whose code it names

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-09.

## Notes
Simpler: in `stampu/views.py`, `stampu/dreams.py` and `stampu/trips.py`, the four "refused while Claude is out" branches each copy the page context, error, words and `claude_out_context()` the same way; one `_out_refusal(ctx_page, words)` helper would save about 10 lines. From M30's review.
