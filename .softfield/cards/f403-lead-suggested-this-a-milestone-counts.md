# Milestone F403: Count a milestone's done tag only under its full key

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f403-lead-suggested-this-a-milestone-counts-start`. Report: [`.softfield/reviews/f403-lead-suggested-this-a-milestone-counts.md`](../reviews/f403-lead-suggested-this-a-milestone-counts.md).
> Planted by the owner on 2026-12-17.

## Notes
lead suggested this:  A milestone counts as signed off from a <key>-done tag even when the tag is from another milestone with the same key: coucou's F1 never gets its review because coucou still carries the old factory's f1-done tag from before the split (F2 and F3 would hit it too). Only count a tag whose commit holds the card's doc, and never give a new card a key that already has a -done tag. -- i'm not entirely convinced, but fix it and keep it simple

## Plan

One lead ticket, `f403-01-done-tag-by-full-key`: a `-done` tag counts only under the card's full key.

### What the code says (2026-12-17)
- `runner/milestone.py` `signed_off`: the doc's "Status: done" first, then `git tag --list <full key>-done <short key>-done`. The short-key alternative came with f4-15 (2026-10-03, `After:` lines), before `full_key` resolved a short key from the doc.
- `runner/owner.py` `signoff` writes "Status: done" into the doc and tags `<full key>-done` in one commit, so every card the runner signed off has both; the tag is only a fallback.
- coucou (metrics, project 1): F1 is `f1-retire-docs-backlog-md-a-lead`, state ready; coucou's other milestones are `m0`–`m6`. The stale tag is `f1-done` (Softfield's own `f1-done`, `f2-done`, `f3-done` also exist here, from before `before-softfield-split`, and their docs are short-named `.softfield/cards/f1.md` etc., so their full key is the short key).
- coucou's M6, "Why F1's review never starts after its last ticket merged", is the question this card answers.

### Decisions
- **D1. Only `<full key>-done` counts.** `signed_off` drops the `<short key>-done` alternative. A short-named card's full key is its short key, so Softfield's F1–F3 still count; a long-named card counts only its own tag. Builds on: `full_key`, `owner.signoff`'s tag. Removes: the short-key lookup. No new mechanism.
- **D2. Not done, on purpose:** checking that the tag's commit holds the card's doc (docs moved folders and were renamed since the old tags, so a real sign-off could fail it; and the full-key check already tells the two apart), and skipping keys with a `-done` tag in `next_key` (a git call on every plant, gaps in the numbers, and nothing left for it to catch after D1).

### Ruled out
- Deleting coucou's stale `f1-done` tag by hand: it fixes F1 only, F2 and F3 would hit the same, and it is the old factory's history.
