---
id: f377-02-review-brief-names-the-bullet
milestone: f377-simpler-in-stampu-views-py-stampu
agent: lead
area: factory
difficulty: 1
depends_on: []
files:
  - runner/prompts.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
A project's review writes its `Simpler:` lines under "6. What next"'s Product bullet, since they name the project's own code; Softfield's own review keeps writing them under Factory.

### Context
- `.softfield/cards/f377-simpler-in-stampu-views-py-stampu.md`: "What happened" and Decision D2.
- `runner/prompts.py`, `REVIEW`: the paragraph after "After correctness, look for complexity (ADR 52)" says `write at most two quoted > Simpler: … lines under "6. What next"` without a bullet. Name the Product bullet and why (the project's own code, so the line plants on its board).
- `runner/prompts.py`, `REVIEW_FACTORY`: its `.replace` calls turn Product wording into Factory for Softfield's own review (ADR 52 item 7). Add one for the new wording, so Softfield's brief says Factory there.
- Tests: follow the existing `REVIEW_FACTORY` cases in `tests/runner/test_prompts.py` (search for `REVIEW_FACTORY`).

### Done when
- `REVIEW` tells the reviewer to put `Simpler:` lines under the Product bullet of "6. What next"
- `REVIEW_FACTORY` tells it to put them under the Factory bullet, and contains no "Product bullet" wording for them
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
