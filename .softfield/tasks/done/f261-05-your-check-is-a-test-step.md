---
id: f261-05-your-check-is-a-test-step
milestone: f261-the-review-notes-on-the-planning
difficulty: 2
depends_on: []
agent: lead
files:
  - runner/prompts.py
  - runner/instructions/lead.md
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
What only the owner can check is always a step of the review's How to test, because the card's thread no longer shows the "Your check" lines.

### Context
Read `.softfield/cards/f261-the-review-notes-on-the-planning.md` (D9). Write the test first.
- `REVIEW` in `runner/prompts.py`, the sheet's headings 2 and 3; and items 2 and 3 of "Sign-off sheet" in `runner/instructions/lead.md`, which says the same in its own words.
- `test_the_review_and_lead_md_open_the_sheet_with_in_short` in `tests/runner/test_prompts.py` is the example for a test that both say the same.
- The limit of 5 steps stays: checks that go together share a step, and they come before anything the tests already cover.

### Done when
- both texts say that every "Your check" of section 3 is covered by a step of How to test, still at most 5 steps, and why: the thread shows the steps and not the "Your check" lines
- both say that each line of section 3 reads on its own: it names the thing, and never points at another line or step ("step 3 above")
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
