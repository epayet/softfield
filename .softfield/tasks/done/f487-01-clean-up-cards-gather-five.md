---
id: f487-01-clean-up-cards-gather-five
milestone: f487-there-s-a-lot-of-small
agent: lead
area: factory
difficulty: 1
depends_on: []
files:
  - runner/planner.py
  - tests/runner/test_planting.py
tests:
  - tests/runner/test_planting.py
---

### Goal
A "Clean-ups from reviews" card gathers five `Simpler:` lines, not three, before it goes to the lead.

### Context
- `.softfield/cards/f487-there-s-a-lot-of-small.md`: Decisions D1 and D2.
- `runner/planner.py`, the "clean-ups" section: `GATHER`, `GATHERED_WORDS` and the two comments that say "three" or "third".
- `runner/planting.py`, `_gather`: reads `GATHER` for both rules, so it needs no change.
- `tests/runner/test_planting.py`, the "Simpler: lines gather on one clean-up card" section: three tests fill a card with `ONE`, `TWO` and `THREE` (the third line sends it, the lane, the same line again). Fill it to five there, with one small helper rather than more constants.

### Done when
- the fifth line on a clean-up card queues its first planner message with build, and lines one to four queue nothing
- the sixth line starts a new clean-up card
- the message a full card sends says how many lines it holds, taken from `GATHER`
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
