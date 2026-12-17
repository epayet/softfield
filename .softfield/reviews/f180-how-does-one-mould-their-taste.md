# F180 review: the factory's memory

- **Status:** done, signed off by the owner on 2026-12-17.

**Status:** review round 1 done; ready for your sign-off.

### 1. What changed
- A new **Memory** page (last in More) shows everything every job is told: your preferences, what ships with Softfield, and the picked project's own files, each with who reads it, when it changed and its word count.
- Reviews, planner replies and the weekly report can now suggest a memory line. It shows as a plate with **Keep** and **Drop**. The backfill's 23 lines are waiting for you on the Memory page now.
- A kept `you` or `engineering` line goes into your own `~/.config/softfield/owner.md` or `engineering.md`, never into Softfield's package. Every job reads your engineering taste, the daily backup copies both files, and Claude Code's own memory is off for factory jobs.
- The shipped `owner.md` now holds only preferences, labelled as one person's example. Its craft moved to `lead.md` and Softfield's dashboard taste to `.softfield/project.md`. Matches the mock-up now: the review made the plates show bold and code as formatted text, not raw `**`. The review and thread pictures show no plate only because no stored sheet or reply has a memory line yet.

### 2. How to test it yourself
1. On your phone, open More → Memory: Waiting for you lists 23 backfill lines, then Your preferences, Shipped with Softfield and This project.
2. Keep one `engineering` line. It turns dashed orange at once. After the runner's next pick, `~/.config/softfield/engineering.md` exists (the default plus your line under `## Remembered`, dated, "from the backfill"), and Softfield's repo has no new change.
3. Keep one `softfield` Forget (say "Product work is on hold"). After the next pick, main has a commit `Memory: forget backfill/r…` touching only `.softfield/project.md`.
4. Switch the picker to travel-companion: only This project changes.
5. Drop a line and reload: it's gone from Waiting for you, and no file changed.

### 3. Done when, as of now
- **Met:** `/memory` is last in More, with Waiting for you, then the three parts; each file shows who reads it, when it changed, its words and its text.
- **Your check:** a kept `you`/`engineering` line lands in your own file, started from the author's default, with Softfield's repo unchanged (tested; step 2).
- **Met:** every Claude job, a terminal lead session and every developer read your `engineering.md` (else the default), with a project's own rules after it.
- **Met:** the shipped `owner.md` holds only preferences, labelled as one person's example; every old line's destination is listed in the card's "Split".
- **Met:** the daily backup also copies `owner.md`, `engineering.md` and `known-range.md`, keeping as many copies as for the database.
- **Your check:** the picker changes This project only (step 4).
- **Your check:** Keep shows the plate on its way at once; after the next pick the line is under `## Remembered`, dated and sourced, committed for a project's file, and gone from Waiting for you (steps 2 and 3).
- **Met:** a Forget or Change that matches no line, or several, says why on its plate and changes nothing. The review fixed this: such a line used to vanish from the Memory page with no reason given.
- **Met:** Drop takes a line off for good and changes no file.
- **Met:** a review's Remember line is drawn as a memory plate, not a Plant idea, and so is a planner reply's `remember` point. The review fixed the reply plates: a reply's second line used to post the first one's id.
- **Met:** the backfill's lines wait on the Memory page.
- **Met:** factory Claude jobs (and the setup session) start with Claude Code's auto memory off, and F194's mock-up lesson is in `lead.md`'s Planning room.

### 5. Decisions made along the way
- **A refused line stays in Waiting for you, with its reason, Keep again and Drop.** Otherwise a backfill or report line whose words no longer match vanished with no word, and the plan says only kept or dropped lines leave. *The review.*
- **One Forget per line for the old priorities list.** Forget acts on exactly one line, so the backfill clears the seven numbered priorities one plate at a time rather than adding a block-delete verb. *Lead, f180-09.*
- **Your preference files are copied right after the database's, and a failure there never holds the database copy back.** The other option was copying them together, where one unreadable file would stop the database's copy. *Lead, f180-12.*
- **`everywhere` was dropped as a scope.** Your own scopes (`you`, `engineering`) post to the factory's project. The briefs and `lead.md` now name only the scopes the runner accepts. *Lead, f180-05 and f180-16.*

### 6. What next
- **Factory:**
  - A dashboard button can post a request kind that `/requests` doesn't accept: F180's Keep and Drop were refused until f180-17. A check would catch it (see lesson 1).
    > Add a test that collects every `kind` a dashboard template posts in its hx-vals and fails when one is missing from `KINDS` in `factory_dashboard/requests.py`.
  - Once a few lines are kept, editing your own files from the page would finish the loop.
    > The Memory page could let me edit my own owner.md and engineering.md in place, so I can tidy or reorder kept lines without a terminal.
    > Each kept memory line could show the reviews and replies that followed it, so I can see whether a preference actually changed the factory's work.

### 7. Left for later
- A plate scoped to a project name that isn't registered posts to a project the dashboard rejects, while the plate already shows on its way. The briefs name the real scopes, so this hasn't happened.
- `memory_vals` sends its value as JSON text while `idea_vals` beside it sends an object. Both arrive the same, so this is harmless.
- Two near-identical thread tests remain for a remember point whose action isn't a line (`tests/factory_dashboard/test_thread.py`).

### 8. How the work went
- **The plates' buttons never reached the runner until f180-17:** `remember` was missing from the dashboard's request kinds. The first checkpoint's tests built the HTML but never posted it, so nothing failed. The second checkpoint asked for a test on the real page, and that is how the bug was found.
- **Two readers of one id gave it two numbers:** the thread numbered each point on its own, while the Memory page numbered a reply's points together. Both now call `memory.reply_suggestions`. The checkpoints read that code and missed it.
- **Checkpoints paid off:** two passes found 10 real findings, all routed to tickets or fixed before the review.

<!-- runner report -->
<!-- /runner report -->
