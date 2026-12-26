# Milestone F406: Say on the desk's To sign off row when the lead replied since the review

> **State:** done · **Area:** factory · **Origin:** review · **From:** F382 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f406-the-desk-s-to-sign-off-start`. Report: [`.softfield/reviews/f406-the-desk-s-to-sign-off.md`](../reviews/f406-the-desk-s-to-sign-off.md).
> Planted by the owner on 2026-12-19.

## Notes
The desk's To sign off row could say "the lead replied since the review" when it did, from the same since-the-review data, so I know before opening the card. From F382's review.

## What we know (2026-12-21)
- A To sign off row is built by `_ripe` in `factory_dashboard/planning.py`: "reviewed N ago · waits for your sign-off", the time from `reviewed_at` (the latest ended `review` job, F382 D1). Then `_ripe_takes_its_thread` swaps in the card's conversation row from Your answers wanted: dashed "being revised · …" while the lead owes a reply, else "the lead replied N ago · reviewed, waits for your sign-off". `_with_proposals` then adds "· N key points" and the proposals' parts.
- That "the lead replied" comes from the thread's **last message** (`_answers_wanted`: last author the lead, thread not archived), not from the review: it never says whether the reply came after the review, nor whether it changes the sign-off. A lead reply from before the review reads the same. In practice threads are archived when their plan is settled (F75), so the false case is rare: of the last 15 done cards, 13 had their last lead reply before the review, all on archived threads; one (F359, Edit a waiting idea) had a lead reply four hours after its review.
- F382, Say at the top of a card waiting for sign-off what happened since its review (done), built `since_review(reviewed, messages, proposals)` and `_since_stands(lines, proposals)` in `factory_dashboard/thread.py`; only `thread_page` calls them, with the thread's messages including the owner's waiting ones. `_since_stands` returns one long sentence (D3 of F382), too long for a desk row.
- `factory_dashboard/thread.py` imports `planning.py`, so the desk reaches thread.py with a local import and a comment, as `milestones.py` and `overview.py` already do.
- No card waits for sign-off today; the mock-up uses F180's, F359's and F394's real times.

## Expected outcome
A To sign off row says, on a line of its own, when the lead replied since the review and, in a few words, whether the sign-off still stands ("an answer only; the review stands", "its replan waits for your approval"), from the same since-the-review data as the card's plate. Picture: `.softfield/cards/f406-mockup/sign-off-rows.html`.

**Done when:** a ripe card whose lead replied after its review shows "Since the review · the lead replied N ago · …" on its desk row; one with nothing since its review, or only replies from before it, shows "reviewed N ago · waits for your sign-off" and no such line; a row whose message waits for the lead stays dashed, "being revised", as today.

## Decisions
- **D1. One rule, two lengths.** `_since_stands` in `factory_dashboard/thread.py` returns both the sentence the card's plate shows and a short form for the desk, from the same first-match rule: `SinceReview` gains `brief: str`. Short forms, in F382 D3's order: nothing since → ""; your message waits → "your message waits for the lead"; plan or replan approved → "its replan was approved: new tickets come first" ("plan" for a plan); one open → "its replan waits for your approval"; other drafts open → "new drafts wait; the review stands"; else → "an answer only; the review stands". The plate's sentences don't change.
- **D2. One loader for a card's since-the-review from what is stored.** `card_since_review(conn, project, project_id, card, key, known) -> SinceReview | None` in `factory_dashboard/thread.py`: `reviewed_at` for the milestone's full `key`, the thread's stored messages (`_messages`), their proposals (`_proposals`, `_reply_proposals`), then `since_review`. None with no review time or no thread. `thread_page` keeps calling `since_review` with its own list, which adds the owner's waiting messages.
- **D3. The row.** `DeskItem` (`factory_dashboard/coming.py`) gains `since: str | None` (kw-only, default None). In `desk()`, after `_ripe_takes_its_thread`, each ripe row that is not on its way and whose `card_since_review` has a lead line gets `since = f"{ago} ago · {brief}"` (the latest lead line's time; the page writes "the lead replied" before it, D4), and its words become `_ripe`'s own "reviewed N ago · waits for your sign-off" (so a reply from before the review no longer reads as one). A ripe card with no review time keeps today's words. `planning.py` imports `card_since_review` inside the function, with a comment saying thread.py imports planning.
- **D4. Where it sits.** On /planning's desk, inside the row's link, between the title and the words: a `.desk-since` line, a striped tag "Since the review" in ink, "the lead replied" in the lead's colour (`--opus`, as `.stamp.lead`), then `item.since` in mono. No status colour. Other pages that count the desk (Overview, Projects) draw nothing new.
- **D5. Builds on** `since_review`, `_since_stands`, `reviewed_at`, `_ripe_takes_its_thread` and the desk row; adds one field and one loader; makes removable the ripe row's "the lead replied N ago · reviewed, waits for your sign-off" words, which D3 replaces in the same ticket (kept only for a ripe card with no review time).
- **D6. Who builds:** developers, both, following F382's two tickets: 01 the data and the row's words (D1–D3) with tests, 02 the line on the page (D4).

## Before and after
- `/planning`

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | since-the-review-on-the-desk | developer | 3 | – | D1, D2, D3, D5 |
| 02 | since-line-on-the-row | developer | 2 | 01 | D4 |
