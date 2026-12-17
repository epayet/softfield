---
id: f403-01-done-tag-by-full-key
milestone: f403-lead-suggested-this-a-milestone-counts
difficulty: 2
depends_on: []
files:
  - runner/milestone.py
  - tests/runner/test_milestone.py
tests:
  - tests/runner/test_milestone.py
agent: lead
area: factory
---

## Goal
A milestone counts as signed off from a `-done` tag only when the tag carries its full key, so an old short tag from another milestone with the same short key (coucou's `f1-done`, from before the split) no longer stops its review.

## Context
- `runner/milestone.py`: `def signed_off` checks the doc's "Status: done" line, then `git tag --list` for `<full key>-done` **and** `<short key>-done`. The short form is the bug: coucou's F1 is `f1-retire-docs-backlog-md-a-lead`, and the old factory's `f1-done` tag (Softfield F1's, shared before the split) makes it look signed off, so `due_reviews` never starts its review.
- `runner/owner.py`: `def signoff` always writes "Status: done" into the doc and tags `<full key>-done` in the same commit, so the short-key alternative is never needed for a card signed off by the runner. A card whose doc is short-named (`.softfield/cards/f1.md`) has the short key as its full key, so its `f1-done` still counts.
- Card decision D1 in `.softfield/cards/f403-lead-suggested-this-a-milestone-counts.md`.
- Existing tests to extend: `tests/runner/test_milestone.py` (`test_a_reviewed_or_signed_off_milestone_isnt_due_again`, `test_a_milestone_waits_until_its_after_is_signed_off`).

## Done when
- `signed_off(repo, "f1")` is False when the only card is `.softfield/cards/f1-new-thing.md` (not done) and the repo has a `f1-done` tag; it is True once a `f1-new-thing-done` tag exists.
- A short-named card (`.softfield/cards/f9.md`, or no doc at all) with a `f9-done` tag is still signed off, as today.
- A doc that says "Status: done" is signed off with no tag at all, as today.
- With that stale `f1-done` tag, `due_reviews` lists the long-named F1 once its tickets are all done.
- `signed_off`'s docstring says only the full key's tag counts, and why (the stale tag from the split).
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
