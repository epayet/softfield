# Milestone F311: Undo a wrong merge in one press, and the lead merges less

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f311-i-can-t-really-comment-on-start`. Report: [`.softfield/reviews/f311-i-can-t-really-comment-on.md`](../reviews/f311-i-can-t-really-comment-on.md).
> Planted by the owner on 2026-11-26.

## Notes
I can't really comment on a merge. If it merged something that i want to keep the original note separate or tweak it, i can't. It merged with a non planted seed recently about engineering taste that i wanted to explore further but didn't leave many notes on that yet, it assumed it was the same thing as something more recent planted

## What happens today (from the code, 2026-11-26)
- The lead merges on its own, at once (F49 D1). On 2026-11-26 it merged F307 (the factory's memory) into F180 ("How does one mould their taste in the factory") because F307's note said it "leads into my idea to manage and influence global engineering taste". "Leads into" is a link, not a repeat. F180 was then renamed "The factory's memory…" and planned as memory (ADR draft, ten tickets on `plan/f180`), so the taste question has no card of its own.
- The only way back is F49 D6, "undo by asking": the lead proposes a `seed` on the kept thread. That can't work: `_seed` in `runner/requests.py` plants only the general thread's seeds and refuses a card thread's.
- On the merged-away page (`/planning/f307`), the merge point still shows "Comment…", but the page has no Send box (`{% if merged_on|length != 1 %}` around `#reply` in `thread.html`), so a comment there goes nowhere. On the kept page (`/planning/f180`) the "Merged here: F307…" line is a link, with nothing to press.
- The proposal page says "To undo it, say so on the kept card's thread" (`proposal.html`), which leads to the dead end above.
- The planner's brief asks for a merge when a card repeats another "even in other words" (`runner/prompts.py`), and says nothing about cards that are only related.

## Outcome
Fewer wrong merges, and a wrong one is undone in one press. The lead merges only cards that ask for the same thing. Every merge shows a "Not a repeat: split it back" button on both cards' pages. Pressed, it shows as on its way at once. At the runner's next pick, with no Claude job, the merged-away card comes back with its notes and its own thread, ready for you to write on.

## Done when
- On `/planning/f307`-like pages (a card merged away) and on the kept card's page, each merge has the button "Not a repeat: split it back". The dead "Comment…" boxes on a merged-away page are gone.
- Pressing it replaces it at once with a dashed "Splitting back at the runner's next pick".
- At the next pick, the card is back in `.softfield/cards/` as it was before the merge, back on the board, its thread open again with a line saying it was split back. The kept card's notes no longer hold its "### From …" section. The kept thread says so too. If the kept card has drafts on its plan branch, the lead is queued there to check they still fit.
- A planner reply on a card that only relates to another names that card in a point and proposes no merge.
- To test: plant two related but different ideas, let the lead merge them (or merge one by hand on a test project), press "split it back" on either page, and check both cards, both threads and the board, on a phone too.

## Decisions
- **D1 Merge only the same ask.** The planner's brief (`prompts.PLANNER`, the repeat paragraph): a merge is for a card that asks for the same change or the same question as another, even in other words. A card that leads into, builds on or relates to another isn't a repeat: the lead names the other card in a point and merges nothing. A kept card's title still covers its own note after a merge: the lead doesn't rename it to the duplicate's subject alone. Replaces "even in other words" as the only test.
- **D2 The `split` request, no Claude.** A new request kind `split`, subject the merged-away card's short key (`f307`), no value, applied by the runner at its next pick (`runner/requests.py`, beside `_drop_seed`, in `_COMMITS`):
  1. It finds the latest commit on main whose subject is `<DUP> merged into <KEPT> by the lead` (or `by the owner`). Refused with no such commit, or when the duplicate's card doc is on main already.
  2. It brings the duplicate's doc back from that commit's parent, at the path the commit removed, and removes from the kept card's Notes the `### From <DUP>: …` section the merge wrote (to the next `###` or `##` heading). If the kept card is gone or the section was edited away, the doc still comes back and the result says what was left.
  3. It removes the thread's export the merge made (`.softfield/planning/<dup full key>.md`): the thread is in the metrics database again. One commit on main: `F307 split back out of F180 by the owner`.
  4. In the database: the card is back on the board (as a planted card is), the duplicate's thread is opened again (unarchived) with a lead line "Split back out of F180: this is its own card again", and the kept thread gets "F307 split back out: its notes are on its own card again". The duplicate leaves the kept thread's unread merges. The duplicate's notes carried to the kept thread as a message (f49-03) stay as history.
  5. When the kept card has drafts on `plan/<kept>`, a planner job is queued on the kept thread with the message "F307 was split back out of this card: check this card's drafts still fit without its notes." With no drafts, nothing is queued.
- **D3 The button, on both pages.** `thread.html`: in `#merged-on` (the merged-away page), under the "Merged into…" line; and beside each "Merged here: …" line in the card head (the kept page). `btn plain`, "Not a repeat: split it back", aside "Brings F307 back as its own card, at the runner's next pick". On press it becomes the dashed pill, as Sign off does (`#signing-off`), and `factory_dashboard/coming.py` lists a waiting `split` like a waiting `drop_seed`, so a reload still shows it on its way. On a merged-away page the points' "Comment…" boxes go: there is no box to send them with. Picture: [`f311-mockup/split-back.html`](f311-mockup/split-back.html).
- **D4 What it replaces.** F49 D6 ("undo by asking", via a `seed` the runner can't plant from a card thread) is replaced by D2. `proposal.html`'s "To undo it, say so on the kept card's thread" becomes "Not a repeat? Split it back from either card's page." Builds on F49's `_merge`/`_merged` (D2 is their inverse) and the `drop_seed` request (its button, its on-its-way line). Adds no table and no setting.
- **D5 Who builds it.** D1 and D2 are in `runner/` (protected): the lead's, test-first. D3 and D4's page text are a developer's, following the Remove seed button and Sign off.
- **D6 Tweaking a note** (the owner's "or tweak it"): once split back, the card has its own thread and the owner writes on it as on any card. Editing a card's notes in place isn't part of this card.

### Round 2 (the owner, 2026-12-25)
The owner, on the built card: splitting isn't worth suggesting once the kept card is at review, "or even when the milestone has already started growing"; a done card with six merges makes them scroll past the split buttons to reach the review.

Found (2026-12-25): that card is F51 (done; six "Merged here" lines, five with the button, all in `#card` above `#review`). F65 (at review) has four, F265 (growing, 8 of 11 tickets done) three. No `split` request has ever been sent. "Growing" on the board is a card with a ticket started (`STARTED` in `factory_dashboard/board.py`, F154 D3).

- **D7 No split once work has started.** The button shows only while no ticket of the kept card has started (and it isn't done). Same rule on both pages, so it changes D3's "every merge has the button". A split already asked for still shows as on its way. The runner is unchanged: it doesn't refuse a late request. Cost: a wrong merge into a card already growing (F430 into F265 on 2026-12-24, F410 into F65 on 2026-12-23 were such late merges) has no undo button; the idea is planted again. Ruled out: keeping the button on the merged-away page only, two rules for a rare case.
- **D8 Merges fold.** On a started card, two or more "Merged here" lines are one closed fold with their count; one stays a line. A card not started keeps its lines open, as a wrong merge must be seen to be undone. Picture: [`f311-mockup/merges-fold.html`](f311-mockup/merges-fold.html). Builds on the review's `details.part` fold; adds no table, setting or request.

Done when, for this round:
- `/planning/f51` shows one line, "Merged here · 6 cards", with no split button, and the links inside it still work.
- `/planning/f176` (merged into F51) has no split button.
- A merge into a card with no ticket started still has its button on both pages.

## Before and after
- `/planning/f307`
- `/planning/f180`
- `/planning/f51`
- `/planning/f176`

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | merge-only-the-same-ask | L | 2 | – | D1: the planner's brief merges only the same ask |
| 02 | split-request | L | 5 | – | D2: the runner splits a merged card back out, no Claude |
| 03 | split-button | D | 3 | 02 | D3, D4: the button on both pages, on its way at once; dead comment boxes go |
| 04 | no-split-once-started | D | 3 | – | D7, D8: no button once work has started; two or more merges fold |
