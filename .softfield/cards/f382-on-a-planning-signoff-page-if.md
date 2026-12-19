# Milestone F382: Say at the top of a card waiting for sign-off what happened since its review

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f382-on-a-planning-signoff-page-if-start`. Report: [`.softfield/reviews/f382-on-a-planning-signoff-page-if.md`](../reviews/f382-on-a-planning-signoff-page-if.md).
> Planted by the owner on 2026-12-10.

## Notes
on a planning signoff page, if i don't sign off yet and i comment on something and the reply comes back, on a glance it's hard to know whether it has done something since the original signoff request. i have to scroll down to see if there's a reply to my previous question. sometimes if it replanned something, i can see it at the top, but if it still says approved i'm guessing this is a fresh signoff, but maybe i got a reply anyway so i scroll down to see. it's not super clear

## What we know (2026-12-10)
- A ripe card's thread (`factory_dashboard/templates/thread.html`) draws, top to bottom: the card head with "This card's steps", Your note (folded), the whole review with Sign off, then the conversation. On F180, The factory's memory, the lead's 12:24 reply to the owner's 10:18 comment starts about three phone screens down, under the review (reviewed 07:52).
- The steps strip shows the proposals of the latest lead message that lists any (`_proposals` in `factory_dashboard/thread.py`), with no word of when they came. A reply without drafts leaves the strip as it was, so a plan approved before the review still reads "approved": the "is this a fresh sign-off?" doubt in the note.
- No time of the review is stored on the card: the desk's "reviewed N ago" is the latest ended `review` job of the milestone (`_ripe`, `factory_dashboard/planning.py`).
- F261, A short review on the card's thread (ready), shortens the review plate; it helps, but the reply still sits under it and nothing says whether it changed anything.

## Expected outcome
At the top of a card waiting for sign-off, one plate says what happened since its review: your messages and the lead's replies with their times, any new drafts, and in one line whether the sign-off still stands, with a jump to the reply. Picture: `.softfield/cards/f382-mockup/since-the-review.html`.

**Done when:** on a phone, F180's thread shows, without scrolling, that the lead replied at 12:24 with a new mock-up and replan; a ripe card with no message since its review says "Nothing since the review"; a reply with no drafts says the review stands.

## Decisions
- **D1. When the review ended is one function.** `reviewed_at(conn, project, key) -> str | None` in `factory_dashboard/planning.py`, the query `_ripe` runs today (the latest ended `review` job of the milestone); `_ripe` calls it, and so does the thread. Nothing new is stored.
- **D2. What the plate holds.** `since_review(...)` in `factory_dashboard/thread.py` returns `SinceReview(reviewed: str, lines: list[SinceLine], stands: str)` or None. Shown when the card has a stored review (`_review` is not None) that isn't signed off yet. `lines`: each owner message and lead reply on the thread after `reviewed`, oldest first, at most the last four: `SinceLine(who, at, words, drafts)`, `who` "owner" or "lead", `words` the owner's text or the lead's first sentence (as F261 D3 cuts one), cut at 120 characters; `drafts` the proposals a lead reply lists, each with its step name, state and link as the strip has them (`Proposal`). An owner message still waiting for the lead is a line too, dashed, with the thread's `next_reply` words.
- **D3. The sign-off line (`stands`), first match wins:** no line → "Nothing since the review: it waits for your sign-off."; your message waits for the lead → "Your message waits for the lead: the sign-off can wait for the answer."; a plan or replan since the review is approved → "The replan was approved: its tickets are built before you can sign off."; one is open → "Still open, but the replan adds tickets: approve it and they are built before you sign off."; other drafts open (mock-up, ADR) → "The review stands; the new drafts wait for your approval."; else → "The review stands: an answer only, nothing new to approve." (with "plan" for a plan).
- **D4. Where it sits:** in the card head, right under the title and merge links, above "This card's steps". "Read the reply ↓" jumps to the lead's latest message, which gets `id="latest-reply"`. Themed as the mock-up: plate header with the hazard stripe, corner ticks, the owner's and lead's own stamp colours for who; no status colour. Nothing on the thread moves; F261 shortens the review under it.
- **D5. Builds on** `_review`, `_proposals`, `next_reply` and the `.aside`-style plate; makes nothing removable: the strip stays (it is the way to the proposals' pages).
- **D6. Who builds:** developers, both: 01 the data (D1–D3) with tests, 02 the plate (D4), following `_build_plate` and its `card-head-note`.

## Before and after
- `/planning/f180`

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | since-the-review-data | developer | 3 | – | D1, D2, D3 |
| 02 | since-the-review-plate | developer | 3 | 01 | D4 |
