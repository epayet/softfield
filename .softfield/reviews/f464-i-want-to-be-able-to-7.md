# Review: F464, A review says the lines added and removed, and links its commits on GitHub

- **Status:** reviewed on 2026-12-28, round 1; three should-fix and one nit, all fixed by the review. Ready for your sign-off.

## Sign-off sheet

### In short
A finished card's review says how many lines of code it added and removed, and lists its commits, each linked to GitHub once it is there.
It matches the plan; the card page's list was off the mock-up, and this review put it right.

### 1. What changed
- On a card's conversation, the review has a closed "Code" fold: "+257 −81 · 5 commits" for F450. Open, it lists each ticket's commit with its own lines.
- On the card's page, a "Code" plate above Sign off says the same. "What it cost" no longer repeats it.
- A commit that is on GitHub has a link to its diff. One that isn't yet shows without a link, and a line says a sign-off brings it.
- The conversation matches the mock-up. The card page's list was indented and its "3 commits" stuck to the title; both are fixed, and the picture seen here was taken before that.

### 2. How to test it yourself
1. On your phone, open F437's page and find the "Code" plate. The count is at the right end of its header, and the list is as wide as the bar.
2. Tap "70b32f8 on GitHub ↗" there: that commit's diff opens on GitHub in a new tab.
3. Open F465's conversation and tap "Code": its commit has no link yet, and the line under it says when it comes.
4. Sign off a card, then open F465 again: its commit is now a link.

### 3. Done when, as of now
- **Met:** F450's conversation has a closed "Code" fold that reads "+257 −81 · 5 commits" and lists the five commits with their own lines, read on the live page.
- **Met:** F437's page has a "Code" plate with "+133 −35", and its three commits have a GitHub link each.
- **Your check:** a commit's link opens its diff on GitHub. The addresses are tested, but this review can't open GitHub.
- **Met:** a commit no sign-off has pushed shows without a link, with the line that says when links come. F465's does so now.
- **Met:** a project with no `origin`, or one that isn't on GitHub, shows the same list with no link and no word about GitHub (tests).
- **Met:** on a reviewed card's page the code lines are said once, in the plate. A card with no review yet keeps them in its Results.

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: `factory_dashboard/templates/milestone.html` still draws its own code lines and bar in the Results of a card with no review yet, beside the ones in `factory_dashboard/templates/_partials/code_part.html`; let one small macro draw the bar and its note for both, about 4 lines less.
  - A feature idea:
    > On a ticket's own page, make its commit a link to its diff on GitHub once it is there, as a review's Code list does: today the page shows the commit's full number as plain text.

### 8. How the work went
- The developer's page ticket for the card page passed every check with a list the mock-up doesn't show: the plate's general list rules won over the new ones. Its tests read only words; one now measures the list in a browser, on a phone and on a wide screen.
- That same ticket also loosened two existing tests, so nothing checked the net lines or that "What it cost" stays quiet. They are exact again.

### 9. What clogged the factory line
- 2 h 24 min of Qwen on f464-02: the first attempt failed the type check, the second ran out of time with two of its own tests failing on a git repository they set up. Sonnet then passed it in 7 minutes for $0.60. The test file now has a small ready-made GitHub checkout (`_github_repo`) for the next ticket that needs one.

<!-- runner report -->
<!-- /runner report -->
