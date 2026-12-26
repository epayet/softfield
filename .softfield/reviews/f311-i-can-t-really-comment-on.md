# Review: F311, Undo a wrong merge in one press, and the lead merges less

- **Status:** reviewed on 2026-12-26 (sign-off round 2); waits for the owner's sign-off.

## Sign-off sheet

### In short
A wrong merge is undone with one button, offered only until work starts on the card that was kept; after that its merges fold into one line.
It matches its plan and both mock-ups, after two small fixes in this review.

### This round
**You asked for no split suggestion once a card is growing or at review, and for the review not to be pushed down by its merges** (25 December).

- **What changed:** once a ticket of the kept card has started, "Not a repeat: split it back" is gone from both cards' pages. Two or more merges are one closed line, "Merged here · 6 cards", which opens on a tap.
- **How to test:** open F51 on your phone. The merges take one line and the review comes soon after it. Then open F176, which was merged into F51: it has no split button.
- **Ticket:** f311-04, plus this review's fix for a ticket that was started and then put back in line.

### 1. What changed
- While no work has started on the kept card, each merge shows "Not a repeat: split it back" on both cards' pages. Pressed, it turns at once into a dashed "Splitting back at the runner's next pick".
- At that pick, with no Claude job, the card comes back with its notes and its own thread, and its notes leave the kept card. If the kept card has drafts, the lead checks they still fit.
- Once work has started, the button is gone and two or more merges fold into one line.
- The lead now merges only cards that ask for the same thing, and names a related card in a point. The "Comment…" boxes that went nowhere are gone from a merged-away card's page.

Matches the mock-up. The pictures were taken before this review made the fold's count slightly larger, as drawn.

### 2. How to test it yourself
1. On your phone, open F51 in Planning: one line, "Merged here · 6 cards", then the review a short way down. Tap the line: the six links open their cards.
2. Open F176: it says it was merged into F51, with no split button.
3. Open F356, where no work has started: its merge of F365 still has the button, and so does F365's page.
4. For a real split, plant the same idea twice in different words, let the lead merge them, then press the button on either page. The dashed words show at once and stay after a reload.
5. After the runner's next pick, reload: both threads say the card was split back, and it is on the board again with its notes.

### 3. Done when, as of now
- **Met:** F51 shows one line, "Merged here · 6 cards", with no split button, and F176 has none (read on the live pages). The links inside work (browser test, phone and wide).
- **Met:** a merge into a card with no work started keeps its button on both pages (read on F356 and F365).
- **Met:** a press shows the dashed words at once, and they stay after a reload (browser tests). The dead comment boxes are gone.
- **Met:** a reply names related cards and proposes no merge: F434's did, for F85 and F260, on 25 December.
- **Your check:** a real split, on a phone too (steps 4 and 5). It passes on a test project, but nobody has split a real merge yet.

### 5. Decisions made along the way
- **A ticket put back in line after an attempt counts as started.** The board already calls such a card growing, so both now use the same rule. The ticket looked only at where its tickets stand now. *The review.*
- **The button says which merge to undo.** F107 is one number used for two cards, merged into F73 and F95; the plan's "latest merge" would have split the wrong one from F73's page. *The review.*
- **No button when the number has a card again.** F65 was merged into F62 and its number was used again, so the runner would always refuse that split. *The review.*
- **When the merge's own card was merged on, the notes stay where they ended up.** F24 went into F16, then F16 into F51: splitting F24 would bring its card back but leave its text in F51. *The lead, on f311-02; kept by the review.*
- **The corner marks left every small hint, on all pages.** They belonged to the set-aside ticket's plate and had spread to all hint text. *The review.*

### 6. What next
- **Factory:** what the page says after a split, the question that started this card, and one wrong line in the session reports.
  > When a split is done or refused while I'm on the kept card's page, update the "Merged here" lines in the header by themselves and say why if the runner refused it; today "Splitting back" stays until I reload (`readThread` in `factory_dashboard/templates/thread.html`).
  > A session report says the local model did the work "on your own GPU" even when Sonnet built the ticket (f311-04, 26 December); count each ticket's tokens under the agent that did it, in `runner/report.py` and in the report's commit line in `runner/messages.py`.
  > How does one mould their taste in the factory? I asked it on F180, which was then planned as the factory's memory, so plan the taste question on its own, starting from what the Memory page does today.
  > When the lead names a related card in a point instead of merging it, show the two cards as related on both their pages, so I can go from one to the other.
  > Simpler: in runner/requests.py, `_send_back` writes, finds and finishes its message with the same lines as `_tell_the_lead`; make it call that one, about 8 lines less.
  > Simpler: runner/planner.py and factory_dashboard/merges.py each keep their own pattern for a merge's heading; keep one in the planner and use it in both, about 5 lines less.

### 7. Left for later
- A wrong merge into a card already being built has no undo button, by plan: plant the idea again.
- A page left open from before work started still shows the button, and the runner doesn't refuse a late press, by plan.
- Editing a card's notes in place isn't part of this card: once split back, you write on its own thread.

### 8. How the work went
- This round's ticket was put off three times by a skip while the local model had it, then Sonnet built it in 27 minutes, at its first full attempt.
- Those skips showed the one gap: the ticket was back in line with work done on it, a case its tests didn't have. They do now.

<!-- runner report -->
<!-- /runner report -->
