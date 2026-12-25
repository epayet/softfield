---
id: f431-02-kinds-of-fix-written-once
milestone: f431-clean-ups-from-reviews-6
area: factory
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/prompts.py
  - tests/runner/test_review_job.py
tests:
  - tests/runner/test_review_job.py
---

### Goal
The stand-in checkpoint's and the pre-review's prompts take the two kinds of fix and the answer's JSON from one text.

### Context
Decision D3, and the three places where the prompts differ, in `.softfield/cards/f431-clean-ups-from-reviews-6.md`.
- In `runner/prompts.py`: `CHECKPOINT_STAND_IN` (from "Skip nits" to its end) and `PRE_REVIEW` (the same stretch).
- One private function above them returns that stretch, taking the words that differ. Both names stay module constants that `runner/review_job.py` fills with `.format`, so the JSON's braces stay doubled in what the function returns.
- `CHECKPOINT` and `CHECKPOINT_SHADOW` have other JSON and stay as they are.
- `test_the_stand_in_prompt_asks_for_the_kind_of_fix_with_a_real_example_path` in `tests/runner/test_review_job.py` guards the first prompt; nothing guards the second.

### Done when
- the two kinds of fix and the JSON with `"kind": "code" | "test"` appear once in `runner/prompts.py`
- each prompt, filled in, has the same words as before, whitespace aside: "merged ticket" in the checkpoint's, "done ticket" and "the card or ticket" in the pre-review's, which keeps its sentence on where a `ticket` id comes from
- a new test pins the pre-review's prompt as the existing one does the checkpoint's: both kinds, an example path that exists, one entry per done ticket and kind, and single braces in the JSON once filled in
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
