# Review: F403, a done tag counts only under the card's full key

- **Status:** done, signed off by the owner on 2026-12-19.

### 1. What changed
- Coucou's F1 is no longer taken as signed off because of the old factory's `f1-done` tag from before the split, so its review can now start. F2 and F3 there won't hit the same problem.
- Every milestone already signed off stays signed off. All of Softfield's own done tags use the full key, F1 to F3 have short-named cards, and every signed-off card in coucou and travel-companion says "Status: done" in its doc.

### 2. How to test it yourself
1. On the dashboard, open coucou's desk: F1 shows its review as due, or running, and not as signed off.
2. Open Softfield's F1, F2 and F3, and any card you signed off in coucou or travel-companion: each still shows as done, and none goes back to review.

### 3. Done when, as of now
- **Met:** `signed_off` is false for a long-named F1 that has only a stale `f1-done` tag, and true once its own `f1-new-thing-done` tag exists. A test covers it and fails without the change.
- **Met:** a short-named card (or one with no doc) with a `f9-done` tag is still signed off, and a doc that says "Status: done" counts with no tag at all.
- **Met:** with the stale tag, `due_reviews` lists the long-named F1 once its tickets are done.
- **Met:** `signed_off`'s docstring says only the full key's tag counts, and why.
- **Met:** all gates pass (`softfield check-all`).
- **Your check:** coucou's real F1 review starts at the runner's next pick.

### 8. How the work went
- Your note doubted the suggestion, and the plan cut it to one line. It dropped the short-key lookup and left out the two extra guards (checking the tag's commit, skipping used keys in the numbering), since the full key already tells the two milestones apart. One lead ticket, merged on the first attempt.

<!-- runner report -->
<!-- /runner report -->
