# Review: F480, Planning: no guessed times, and the lead's replies are always read

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
Planning and the conversations no longer guess a time, and the reply the lead is writing is marked as the queue marks its work. A broken reply is asked for again.
It matches the plan, and the mock-up after one fix by this review.

### 1. What changed
- The bar is gone, with every "about N min" and "any minute now". A reply being written says only how long it has run ("2 min in"), and the others say their place in line.
- The reply being written has the queue's orange frame, tint, glow and "Working now" tag, on your desk and on top of its conversation. The factory now has the tag only.
- When the runner can't read the lead's reply, it asks the lead once to send it again before you see anything. A key point marked both "flagged" and "nothing to do" is read as "needs a look".
- The Overview's waiting card on running times (F33) will say how long, never how long is left. F480 leaves 12 lines of code fewer than it found.

Matches the mock-up, after one fix: The factory now broke "Working now F84, its title · 2 min in" over three lines. The card's pictures don't show the new look, because no reply was being written when they were taken; the review checked it on sample data, on a phone and a wide screen, in both themes.

### 2. How to test it yourself
1. On your phone, write a message on two cards' conversations, then open Planning. Once the lead starts, the first card's row has the orange frame and "Working now", with no bar and no time left; the second says "next, after F…'s reply".
2. On the same page, The factory now says "Working now", the card and how long on one line (a long title wraps), then "Then 1 reply in line."
3. Open the first card's conversation while it is answered: its top line has the same frame, tag and words.
4. Switch between the dark and light themes on both pages, and check that the row stands out and reads well in each.

### 3. Done when, as of now
- **Met:** while the lead writes, the card's row on Planning has the queue's frame, tint, glow and "Working now" tag, with no bar and no time left (tests compare it with the queue's row in a browser: plain, starred, and with proposals).
- **Met:** the line on top of that card's conversation has the same look and words (tests, in a browser).
- **Met:** rows in line say "next, after F84's reply" or "3rd in line" with no minutes, and The factory now says "Then 2 replies in line." (tests).
- **Met:** a fault in the lead's block is read, or sent back to the lead once; if the second reply is broken too, the first shows with its note (tests, for a new project's setup too). No real reply has been broken since this merged.
- **Your check:** the look on your phone during a real reply, on Planning and on the conversation, in both themes.

### 5. Decisions made along the way
- **A reply asked for again keeps the first job as its author.** The stored message stays tied to the job that did the thinking; the second turn is its own row under Jobs. *The lead, on f480-04.*
- **The second turn can't search the web either.** The plan ruled out edits and commands only; sending the same reply again needs none of the three. *The lead, on f480-04.*
- **Anything that only looks like a usage limit also ends the second turn.** The plan said it never waits for a limit; waiting on a doubtful one would hold back the reply you already have. *The lead, on f480-04.*

### 6. What next
- **Factory:**
  - From how this card went:
    > Let a card's "Before and after" list name a test that sets the state up, so its pictures show things that only last a moment, like a reply being written: F480's pictures show none of its new look, and The factory now had broken that line in three since F84 without any picture showing it (`runner/shots.py`).
    > Add to F260, Before pictures on the data kept from just before the card's first merge: keep a copy of the machine's settings (`factory.toml`) with the data, because all four of F480's before pictures failed when the older code refused a newer setting, `effort` on a pi agent.
  - Older complexity in a file this card touched:
    > Simpler: in `factory_dashboard/static/dashboard.css`, the board's `.slot.at-work.lead` and `.slot.at-work.developer` colours and its `.at-work-head .lamp` rules repeat the shared `.at-work` and `.lamp` rules; keep only the lamp's own colour, about 3 lines less.
  - An idea that follows from this card:
    > When the lead is sending a reply again because the runner couldn't read it, say so on the "Working now" line ("sending its reply again"), because today the line just starts again at 0 min.

### 8. How the work went
- Every test passed while The factory now was broken over three lines: they read its words, and nothing looked at where they were drawn. The review took pictures of the page with a reply being written, fixed it, and added a test that measures the line.
- The checkpoint's one point was right: two tests checked only the start of a reply's words, so a guessed time after them would have passed. They now check the whole line.

### 9. What clogged the factory line
- 2 hours: the local model was cut off at 77 minutes on the first ticket, and its second try failed a test of the stylesheet; Sonnet then finished it in 16 minutes. Tickets now ask for at most four things (ADR 73), which should help.

<!-- runner report -->
<!-- /runner report -->
