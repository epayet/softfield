---
id: f311-01-merge-only-the-same-ask
milestone: f311-i-can-t-really-comment-on
difficulty: 2
depends_on: []
files:
  - runner/prompts.py
tests:
  - tests/runner/test_prompts.py
agent: lead
area: factory
---

## Goal
The planner merges a card only when it asks for the same thing as another, and names a card that is only related instead of merging it.

## Context
- Read `.softfield/cards/f311-i-can-t-really-comment-on.md`, "What happens today" and D1.
- The repeat paragraph is in `PLANNER` in `runner/prompts.py` ("Before answering, look for a repeat (f6-12)…"). It asks for a merge when a card repeats another "even in other words", and says nothing about related cards.
- The case that went wrong: F307's note said it "leads into my idea to manage and influence global engineering taste", and the lead merged it into F180 ("How does one mould their taste in the factory"), then renamed F180 to F307's subject. `git show e38d99c0` and `.softfield/planning/f307-on-a-regular-project-using-claufe.md`.

## Done when
- The paragraph says a merge is for a card that asks for the same change or the same question as another, even in other words; that a card which leads into, builds on or relates to another isn't a repeat: the lead names that card in a point and proposes no merge; and that a kept card's title still covers its own note after a merge.
- Every other sentence of the paragraph is unchanged.
- A test in `tests/runner/test_prompts.py` checks the rendered prompt carries the related-card rule and the title rule.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
