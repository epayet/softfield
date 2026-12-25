---
id: f65-07-round-sheet
milestone: f65-what-happens-if-i-comment-on
agent: lead
difficulty: 4
depends_on: [f65-01-review-rounds]
files:
  - runner/milestone.py
  - runner/prompts.py
  - runner/instructions/lead.md
  - docs/workflow.md
tests:
  - tests/runner/test_milestone.py
  - tests/runner/test_prompts.py
---

### Goal
A new round's review tells the owner what changed since their messages, and brings the rest of the sign-off sheet up to date with the card as it is now.

### Context
Read `.softfield/cards/f65-what-happens-if-i-comment-on.md` (D2, D3), then `review_milestone`, `_record_review`, `signoff_sections` and `SIGNOFF_SECTIONS` in `runner/milestone.py`, and `REVIEW` and `REVIEW_FACTORY` in `runner/prompts.py`.
- A review runs a new round when the card has a `<key>-round-<n>-start` tag (f65-01); n is the highest.
- The prompt then gets, for that round only: the owner's messages on the card's thread since the tag's commit (`metrics.planner_messages`, author `owner`), oldest first; and these instructions: put `### This round` before the numbered headings (what changed for each message, how to test it, the tickets), then correct every other section so that it describes the card as it stands now, against the card's doc and its ADRs on main, which later plans may have changed. Text no longer true is replaced, not kept: git has the old report.
- The heading is `###`: `signoff_sections` reads no `##`. `SIGNOFF_SECTIONS` gains `"This round": "round"`.
- `_record_review` stores beside the sections `round_no` (n) and `asked`, a list of `{"at", "text"}`, those same messages, when the sheet has a `round`.
- `runner/instructions/lead.md` ("Sign-off sheet") and the review loop in `docs/workflow.md` say when a new round runs and what it writes, in a line or two each.

### Done when
- a new round's prompt holds each of the owner's messages since the last review, none from before it, and asks for `### This round` and for the other sections to be brought up to date
- a first review's prompt is unchanged
- `signoff_sections` on a report with `### This round` returns `round` and the numbered sections
- the stored sheet has `round_no` and `asked` after a new round, and neither after a first review
- approvals with no owner message since the last review store an empty `asked`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
