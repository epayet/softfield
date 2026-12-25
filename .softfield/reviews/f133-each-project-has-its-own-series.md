# Review: F133, Each project gets its own card letter, and the factory/product area goes

- **Status:** review round 1 done on 2026-12-25; three findings fixed, one in a ticket (f133-06), so another round follows.

## Sign-off sheet

### In short
A project's new cards take its own letter, and factory/product is gone from the board, as in the mock-up.
One gap is being fixed: a project started from the Projects page still begins at M1.

### 1. What changed
- A new card takes its project's letters from one line in its settings, `series`. Softfield says `f`; a project with no line stays on M. No existing card is renamed.
- `softfield init` picks letters no other project in the factory uses: H for "hello", HE if H is taken.
- The board shows no factory or product: one yellow edge for every card, stripes for a bug, and a filter with All and Bugs. The card page and the thread's title lose it too.
- New cards and bug tickets no longer carry an area. Old ones that do are read as before, and it is ignored.

Matches the mock-up, now that the review has turned the tickets' bar on a card back to yellow (it had become orange). The board in the pictures has no card with a bar, so they don't show it.

### 2. How to test it yourself
1. Open travel-companion's board: every card has the same yellow edge, F7 and M4 alike, and the filter says All and Bugs.
2. Open any card from Softfield's board: there is no Area row.
3. Plant an idea in Softfield: it takes the next F number.
4. Once f133-06 is merged, start a project from the Projects page: its first card has the project's own letter, not M1.

### 3. Done when, as of now
The card has no Done when of its own, so these are its decisions.
- **Met:** a card's letters come from its project's settings, and a missing or wrong line reads as M (D1).
- **Met:** the next number counts only that project's letters, and an area sent with an idea is ignored, never refused (D2).
- **Met:** `softfield init` never picks F, M or letters in use, and the terminal setup's guide names the first card with them (D3).
- **Not yet:** the first card of a project started from the Projects page, which is still M1 (f133-06).
- **Met:** new cards and bugs have no area, and old ones still work, the fast lane mark included (D4).
- **Met:** the board, the card page and the thread's title show no area (D5).
- **Met:** reviews and weekly reports keep their product and factory ideas (D6).

### 4. Decisions waiting for you
- **Which letters for epayet.github.io?** It came after the plan and is at M6, on the M that travel-companion uses too. I recommend `e`: its next card would be E1 and its old ones keep their names. The other choice is to leave it on M.

### 5. Decisions made along the way
- **A new project gets two letters when all 26 are taken.** The plan stopped at Z, and setting up a project should never fail for that. *The lead, on f133-02.*
- **An archived project keeps its letters; a forgotten one gives them back.** An archived project can come back, so its letters must not be given away. *The lead, on f133-02.*
- **A project being set up now, with no letters in its settings, will keep its M1.** Its conversation is already on that card. *The review, in f133-06.*

### 6. What next
- **Factory:**
  - The setup session may change a project's letters, and nothing checks the new ones.
    > `softfield doctor` says when another project in the factory already uses this project's card letters, and names that project, so two projects never share them by mistake.
  - The letters can be seen only in each project's settings file.
    > Show each project's card letters on its plate on the Projects page, so I know which project T4 belongs to.

### 7. Left for later
- `series = "t"` in travel-companion's `.softfield/project.toml` and `series = "c"` in coaster-ranker's, as agreed on the thread. No ticket here can write in another project, so they go in at your next terminal session. Until then travel-companion's next card is an M.

### 8. How the work went
- The plan followed `softfield init` in a terminal and missed the Projects page, which writes the first card itself. The before and after pictures couldn't show it either: they were of the board, not of a new project.
- The yellow edge took two tickets, and its test read the stylesheet's text, so it passed while the bar beside the edge was orange. The test now measures the drawn card.

### 9. What clogged the factory line
- The local model's first two attempts at f133-03 were stopped after 20 minutes each with no edit: 40 minutes. The lead's direction ($0.60) got the third through.

<!-- runner report -->
<!-- /runner report -->
