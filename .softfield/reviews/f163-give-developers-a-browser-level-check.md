# Review: F163, the checkpoint and the tickets ask about the second request to an htmx part

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
Checkpoints and new tickets now ask whether a part of a page still works the second time you use it. This matches the plan.
The browser check you asked for isn't built: the plan left it to Travel companion, and it was never planted there.

### 1. What changed
- When developers finish tickets that change a page, the lead's checkpoint now reads what each swapped part is replaced with, and looks for a test that uses the part twice (undo two chips, one after the other).
- A new ticket of that kind names the second use in its Done when, and asks for a browser test in a project that has them.
- Nothing changes on the dashboard, and no project gets a new test from this card.

### 2. How to test it yourself
1. On your phone, open Planning, choose travel-companion and look at your desk: no card there is about a browser check. If you want it, paste the text given under "Decisions waiting for you" in the Plant box and press Plant and ask the lead.
2. When its plan comes back, check that its first test undoes two chips, one after the other, in a real browser.
3. After the next Travel companion card that adds a button to a page, open one of its tickets: its Done when should say what happens the second time you press it.

### 3. Done when, as of now
- **Met:** the lead's checkpoint asks about the second request once, and the two read-only checkpoints that other agents do are unchanged.
- **Met:** the guide for writing tickets has the new line, beside the one about parts that are swapped away.
- **Met:** the tests cover both texts, and all 7,267 runner and dashboard tests pass.
- **Not yet:** your note's own request, a browser check developers can run. Travel companion still has no browser test.

### 4. Decisions waiting for you
- **Should Travel companion get the browser check now?** I recommend yes. Since you approved this plan on 29 October, its checkpoints and reviews found seven more blocking bugs of this kind, in M8, M17, M18, M23 and M53 (for example, "Check prices again" drew the whole page inside its own section). From their descriptions, a browser test of each part would have shown them; the project's tests passed. Text to paste in the Plant box on Travel companion's Planning page: "Give developers a browser check for htmx parts, as Softfield's F163 decided: Playwright loads the page through Django's test client (no server), with the real htmx and the page's own scripts. The lead builds the setup and a first test that undoes two chips one after the other, then adds it to the worked examples. Page tickets then ask for one test that makes the second request, or waits for the second refresh."

### 5. Decisions made along the way
- **Only a part that can be used again needs a test that uses it twice.** As planned, the checkpoint would have reported every swap without one, also a button that works once, like Queue on the Tickets page, and each report can become a developer ticket. *The review.*
- **The checkpoint also reads parts that are updated from elsewhere on the page (`hx-swap-oob`).** The plan didn't name them, but two of Travel companion's bugs since then, in M8 and M53, came from one whose id was missing. *The review.*

### 6. What next
- **Factory:**
  - Builds on this card:
    > When a plan gives me text to plant on another project's board, show it on the thread with a button that plants it there, and keep it on my desk until I plant it or turn it down: F163's text for Travel companion was never planted, and nothing reminded me.
  - Older complexity in the files this card touched:
    > Simpler: `runner/instructions/task-writing.md` still opens with "Evidence so far: 5 tasks" and ends with an open question about M2's four tasks, both long overtaken by the numbers under ADR 73; drop both, about 6 lines less in what the lead reads.

### 8. How the work went
- One ticket, done by Sonnet at the first attempt in under 5 minutes. It wrote the plan's words as they were; the plan was nine weeks old, and reading the bugs found since then is what changed the checkpoint's line.
- The main part of this card depended on text you had to paste on another board. Nothing kept track of it, hence the first idea above.

<!-- runner report -->
<!-- /runner report -->
