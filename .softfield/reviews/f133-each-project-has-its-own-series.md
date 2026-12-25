# Review: F133, Each project gets its own card letter, and the factory/product area goes

- **Status:** review round 2 done on 2026-12-25; every finding is fixed, ready for your sign-off.

## Sign-off sheet

### In short
Each project's new cards take its own letter, from its very first card, and factory/product is gone from the board.
It matches the plan and the mock-up.

### 1. What changed
- A new card takes its project's letters from one line in its settings, `series`. Softfield says `f`; a project with no line stays on M. No existing card is renamed.
- A new project gets letters no other project in the factory uses: H for "hello", HE if H is taken. One started from the Projects page has them from its first card: "Bird log" starts at B1, and its plate and links say so.
- The board shows no factory or product: one yellow edge for every card, stripes for a bug, and a filter with All and Bugs. The card page and the thread's title lose it too.
- New cards and bug tickets no longer carry an area. Old ones that do are read as before, and it is ignored.

Matches the mock-up. The board in the pictures has no card with a tickets' bar, so they don't show that it is yellow; a browser test measures it.

### 2. How to test it yourself
1. Open travel-companion's board: every card has the same yellow edge, F7 and M4 alike, and the filter says All and Bugs.
2. Open any card from Softfield's board: there is no Area row.
3. Plant an idea in Softfield: it takes the next F number.
4. The next time you start a project from the Projects page, look at its plate: "Answer on its first card" opens a card with the project's own letter, not M1.

### 3. Done when, as of now
The card has no Done when of its own, so these are its decisions.
- **Met:** a card's letters come from its project's settings, and a missing or wrong line reads as M (D1).
- **Met:** the next number counts only that project's letters, and an area sent with an idea is ignored, never refused (D2).
- **Met:** a new project never gets F, M or letters in use, and its first card has its letters, from a terminal or from the Projects page (D3).
- **Met:** new cards and bugs have no area, and old ones still work, the fast lane mark included (D4).
- **Met:** the board, the card page and the thread's title show no area (D5).
- **Met:** reviews and weekly reports keep their product and factory ideas (D6).
- **Your check:** a real project started from the Projects page. None has been started since the change, so only the tests have seen it.

### 4. Decisions waiting for you
- **Which letters for epayet.github.io?** It came after the plan and is at M6, on the M that travel-companion uses too. I recommend `e`: its next card would be E1 and its old ones keep their names. The other choice is to leave it on M.

### 5. Decisions made along the way
- **A new project gets two letters when all 26 are taken.** The plan stopped at Z, and setting up a project should never fail for that. *The lead, on f133-02.*
- **An archived project keeps its letters; a forgotten one gives them back.** An archived project can come back, so its letters must not be given away. *The lead, on f133-02.*
- **The setup of a project started from the Projects page can't change its letters.** Its first card is already written with them. In a terminal the setup still can, before the first card. *The review, in f133-06.*
- **A project being set up with no letters in its settings keeps its M1.** Its conversation is already on that card. *The review, in f133-06.*

### 6. What next
- **Factory:**
  - A setup in a terminal may change a project's letters, and nothing checks the new ones.
    > `softfield doctor` says when another project in the factory already uses this project's card letters, and names that project, so two projects never share them by mistake.
  - The letters can be seen only in each project's settings file.
    > Show each project's card letters on its plate on the Projects page, so I know which project T4 belongs to.
  - A review is told to run Softfield's tests one at a time: over 10 minutes, against 2 min 36 s on eight workers.
    > The review's instructions in `runner/prompts.py` give the test command with the project's own number of workers, as the full suite's gate already does, so a review doesn't wait ten minutes for tests that take three.

### 7. Left for later
- `series = "t"` in travel-companion's `.softfield/project.toml` and `series = "c"` in coaster-ranker's, as agreed on the thread. No ticket here can write in another project, so they go in at your next terminal session. Until then travel-companion's next card is an M.

### 8. How the work went
- The plan followed `softfield init` in a terminal and missed the Projects page, which writes the first card itself. That cost a sixth ticket and this second round.
- The yellow edge took two tickets, and its test read the stylesheet's text, so it passed while the bar beside the edge was orange. The test now measures the drawn card.

### 9. What clogged the factory line
- The local model's first two attempts at f133-03 were stopped after 20 minutes each with no edit: 40 minutes. The lead's direction ($0.60) got the third through.
- This review's first test run, one test at a time, was stopped unfinished after more than 10 minutes. The fix is the last idea in 6.

<!-- runner report -->
<!-- /runner report -->
