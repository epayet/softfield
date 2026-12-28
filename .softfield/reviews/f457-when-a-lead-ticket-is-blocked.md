# Review: F457, A ticket blocked with nothing changed says why, in the job's own words

- **Status:** reviewed in one round on 2026-12-28, waiting for the owner's sign-off.

## Sign-off sheet

### In short
When a lead ticket stops without changing anything, the desk, the ticket's page and the card's thread now show why, in the job's own words.
It matches the plan and the mock-up. No ticket has been blocked this way since, so only tests have shown it so far.

### 1. What changed
- On the desk and on the ticket's page, a plate headed "The job said" sits under the reason. It stays when the lead's fix arrives, and on the desk it goes as soon as you press a button.
- The words are plain text of at most 400 characters. The runner's message on the card's thread has them too, and the whole message is kept in the run's folder for the lead.
- Lead tickets are now asked to open that message with the reason, in two or three plain sentences.
- Matches the mock-up. The after pictures can't show it, as no ticket is blocked right now; the review compared the two plates drawn from test data.

### 2. How to test it yourself
1. The next time a ticket is blocked with "the lead ticket changed nothing", open your desk on your phone: "The job said" should tell you why, clearly enough to choose a button.
2. Tap the ticket: its page has the same plate under the reason.
3. Open the card's thread: the runner's message has the same words after "It said".

### 3. Done when, as of now
- **Met:** a lead ticket that changed nothing shows "The job said" on the desk and on its own page, and the same words in the runner's message on the thread (tests).
- **Met:** the words are plain text of at most 400 characters, cut between words with "…" (tests, one of them on a shortened copy of the real message of F81's ticket 13, blocked this morning).
- **Met:** "N tickets wait behind it" stays beside the runner's reason, before the job's words (tests).
- **Met:** a job that left no words, and a block for any other reason, look as before (tests).
- **Met:** the whole message is in the folder the runner names (tests).
- **Your check:** the words of the first real block tell you enough, on your phone.

### 5. Decisions made along the way
- **A job cut off at its time limit counts as having said nothing.** Its last message is then the runner's own "timed out", not the job's words. *The lead, on f457-01.*
- **The empty branch is deleted only when the job left words.** The plan deleted it every time, but also asked that a block with no words look as it does today. *The lead, on f457-01.*
- **The browser's notice of a blocked ticket carries the words too.** It shows the desk item's whole text, which the plan didn't mention. The review kept it, as it says why at once; the phone's notification is unchanged. *The review.*

### 6. What next
- **Factory:**
  - Building on this card, 18 of the 28 blocked tickets on record changed nothing:
    > In the weekly report, say how many lead tickets stopped without changing anything and why, grouped from the jobs' own words, so I can see what the plans keep getting wrong.
  - An older fault, seen in the after pictures:
    > On a phone, a finished ticket's page scrolls sideways because the commit's long hash doesn't wrap (`factory_dashboard/templates/ticket.html`); let it wrap, or show its first characters.
  - Older code in the files it touched:
    > Simpler: in `tests/factory_dashboard/test_blocked.py` and `tests/factory_dashboard/test_tickets.py`, about ten older tests write a blocked ticket's rows by hand; let them use `_blocked_with_a_fix` and `_changed_nothing`, which do it already, about 120 lines less.

### 7. Left for later
- If a second agent undoes a first agent's failed work and then stops, the branch goes, and the first agent's commits with it. It's rare and the undoing is deliberate, so nothing is planned.

### 8. How the work went
- All three tickets passed at the first attempt: one by Sonnet, two by the local model in about 25 minutes each.
- The pages were right, but several of the local model's tests couldn't fail: one measured a box that stays narrow either way, and one never set up the case in its name. The review rewrote them, about 240 lines shorter, and saw the wrapping and hiding checks fail without the change.

<!-- runner report -->
<!-- /runner report -->
