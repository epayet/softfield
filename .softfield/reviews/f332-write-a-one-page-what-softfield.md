# Review: F332 A one-page "What Softfield is", and a README that opens with it

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- A new page, `docs/what-softfield-is.md`, says what Softfield is, how the work flows, six things that set it apart, what it is not, and how it compares with four other tools as of December 2026.
- The README now opens with a short version: the aim, the one line, four strengths and a link to the page. It names no competitor.
- "How it works" now tells the truth about a developer's third attempt (Sonnet does the work) and lists all the checks.
- Dead links in the pages a newcomer reaches next are fixed, and a moved file now fails the tests.

### 2. How to test it yourself
1. Open the README on GitHub, on your phone, and read only the part above "Status": does it say in a minute what Softfield is?
2. Tap "What Softfield is" and read the page as if you had never seen it.
3. In "Compared with", tap the four product links and check that each line is fair.
4. At the bottom, tap "how it works", then its links to the ticket format and the developer's notes.

### 3. Done when, as of now
- **Met:** the page holds the draft you approved, on 30 lines, with a dated comparison that links each product.
- **Met:** the README opens with what Softfield is, the one line, four of the six points and the link, with no competitor, price or model version.
- **Met:** step 6 of "How it works" describes the third attempt as ADR 58 does, and so does its diagram.
- **Met:** a test checks the page's links and that the README links the page; a made-up link is caught. The runner and dashboard tests pass (5,420).
- **Your check:** that the page sounds like you, and that the lines on other tools are still right. This review checked the claims about Softfield against the code, but did not open the outside links.

### 5. Decisions made along the way
- **The page says which checks the lead's own tickets skip.** The draft said every branch passes every check; the lead's tickets may touch protected files, and a refactor's or a tests-only ticket's tests may pass on the old code. *The lead on f332-01.*
- **The link test covers every page in `docs/` and the agents' instructions, not only the new page.** The plan asked for the new page alone, which led straight to dead links. *The review.*
- **ADR 00 and ADR 06 are named without a link in the workflow page.** They were removed from this repo when it was split, so there is nothing here to link to. The other option was to copy them back. *The review.*

### 6. What next
- **Factory:**
  > Remove "Results so far" from docs/how-it-works.md or replace it with today's numbers: it still tells a newcomer about the three tasks of M1.
  > Simpler: in docs/how-it-works.md, replace the list of gates in step 5 with one sentence and a link to the list in docs/workflow.md, so the two can't disagree again; it saves about 13 lines.
  > Show real numbers from my own factory on the "What Softfield is" page, such as tickets merged, how many passed first time and what each model cost, written by a command from the metrics database with the date, so "measured on your own work" is something a newcomer can see.

### 7. Left for later
- The comparison is dated December 2026 and will age; nothing reminds anyone to check it again.

### 8. How the work went
- One ticket by Sonnet, passed at the first attempt in 3 minutes for $0.50. The draft and its research were settled in the plan, so the job was mostly checking claims against the code.
- The test was planned for one page, while the fault was in the pages beside it. It now reads them all, so this kind of dead link can't come back there.

<!-- runner report -->
<!-- /runner report -->
