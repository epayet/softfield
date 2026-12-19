# Review: F98, A pressed button shows it is sending, and the same press is taken once

- **Status:** done, signed off by the owner on 2026-12-19.

## Sign-off sheet

### 1. What changed
- A press on Plant, Remove, Save, Cancel it, Dismiss, Send, Send back, Accept ADR, Approve, Plant it or Queue now turns the button into "Planting…", "Removing…" and so on, dashed in hazard yellow with a belt crawling under it, and it can't be pressed again until the answer comes.
- When no answer comes (an error, a lost connection, 30 s of silence), the button comes back and says in red "Didn't hear back from the factory… press again"; your note stays in the box.
- Pressing the same thing again within a minute is stored once: the double plant of 10 October (requests 359 and 360, 12 s apart) can't happen any more. The console is unchanged.

### 2. How to test it yourself
1. On your phone, open Planning, type a note, choose Just plant, and press Plant: it reads "Planting…" with a moving yellow belt, the box can't be edited, then the note shows in Coming and the box empties.
2. Type another note, turn on airplane mode, press Plant: after up to 30 s the button is back as "Plant", your note is still there and red words say to press again.
3. Turn airplane mode off and press Plant again: one card appears in Coming, not two.
4. On a seed's thread, open Remove seed and press Remove: it reads "Removing…" until "Asked" shows.
5. Pause and Resume in the top bar, and Archive on a thread, look and work as before.

### 3. Done when, as of now
- **Met:** with the request held, Plant turns into "Planting…", disabled, the other send buttons off and the box read-only; a second press stores nothing (browser tests, and the server takes a repeat within 60 s once).
- **Met:** Remove on a seed's thread shows "Removing…" and is disabled.
- **Met:** an error, a lost connection or a timeout gives Plant back with its label, the note in the box and the failure words in red.
- **Met:** after a good answer, Plant behaves as before: the note shows in Coming and the box is empty.
- **Met:** Pause and Archive still behave as before.
- **Met:** all gates pass; the full runner and dashboard suites pass after the review's fixes (4,863 tests).
- **Your check:** the belt and the dashed edge on your phone, in both themes, and the airplane-mode press in step 2.

### 5. Decisions made along the way
- **Queue and Queue it keep the sending look although their page already disables them on press.** A `data-sending` word marks a button the general rule should still draw; the others a page disables (Refresh against main, Set aside on a proposal) stay as their page draws them. *f98-02, developer.*
- **The 30 s limit is set on each request, not htmx's shared setting,** so the pages' live polls keep no limit; a test can shorten it from the page. *f98-02, developer.*
- **Picking another way (Ask, Build, Just plant) while a note is on its way changes nothing,** so the button's "Planting…" isn't redrawn under it. *f98-02, developer.*

### 6. What next
- **Factory:**
  > The board's Send and the Projects page's order post with `fetch` and only say "Sending…": give them the same belt, the 30 s limit and the red "press again" words the other buttons got in F98, from the same rule.
  > When the dashboard takes a press as one already stored (F98's same press within a minute), say so in its answer, "Already asked at 20:14", so I know the first one got through.

### 8. How the work went
- The local model spent two hours on f98-02 (a 76-minute timeout, then a 45-minute failed attempt on the tests) before Claude Sonnet finished it in 12 minutes: a listener shared by every page, checked only by browser tests, was too much for it.
  > Send a ticket whose work is one script shared by every dashboard page, tested only in the browser, straight to Claude rather than the local model.
- The lead's ticket asked for the new colour token "in both themes", so the developer copied it into the light theme though it is built only from colours the light theme doesn't change; the review removed the copy.
  > Add a check to the dashboard's CSS that flags a light-theme token defined exactly as the dark one, since the copy does nothing.

### 9. What clogged the factory line
- f98-02 waited two hours on the local model's two failed attempts (17:51 to 19:52) before the last attempt went to Claude Sonnet.

<!-- runner report -->
<!-- /runner report -->
