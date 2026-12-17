# Milestone F359: Edit a waiting idea or message as often as you like, not just once

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f359-i-can-only-edit-ideas-i-start`. Report: [`.softfield/reviews/f359-i-can-only-edit-ideas-i.md`](../reviews/f359-i-can-only-edit-ideas-i.md).
> Planted by the owner on 2026-12-05.

## Notes
I can only edit ideas i've planted but the runner hasn't picked them up yet only once.

## Why it happens
F14 D5 made a waiting plant or message editable once: after one Save, its row shows the edit on its way and opens no more (`planning.html`'s `item.change` branch, `thread.html`'s `msg.waiting and not msg.change`). On 2026-12-05 the owner planted F355 at 15:07, edited it at 15:17 (requests 2141 and 2146) and could not edit it again until the runner's pick at 15:43. The runner already takes several edits: it applies open changes oldest first, each onto the words the last one left, so the last wins (`apply_requests` in `runner/requests.py`, `test_two_edits_apply_oldest_first_and_the_last_wins`). Only the pages stop it.

## Outcome
A plant in Coming seeds, or a message waiting on a thread, can be edited as often as the owner likes until the runner takes it. Cancelling stays final.

## Done when
- after a saved edit, the plant's row in Coming seeds still opens, its box holding the latest words, and Save sends another edit
- a message waiting on a thread keeps its Edit button after a saved edit, its box holding the latest words
- the row keeps its dashed orange edge while any edit is on its way; a cancelled one stays closed and struck through
- at the runner's pick, the last edit's words are the ones planted or sent

## Decisions
- **D1. Pages only, nothing in `runner/`.** The runner already applies every open change in order and the last edit wins; the dashboard just stops hiding the editor. Builds on F14's `change` request and `open_changes` (`factory_dashboard/overview.py`); adds no request kind, table or setting.
- **D2. Replaces F14 D5** ("a change waiting on it can't be changed again"): now an edit on its way can be edited again; only a cancel closes the row.
- **D3. The box holds the latest words.** `Change` (`factory_dashboard/overview.py`) also carries the latest edit's text, so the plant's editor opens on what was last saved, not on the first words. The thread already shows an edited message's latest text (`thread.py`, `_edited`).
- **D4. No limit, no merge of edits.** Each Save is one more `change` request; the runner finishes them all at its pick. No cap on edits is needed: each is a small row the owner sent by hand.

- **D5. Only a Save or a Cancel redraws Coming** (owner, 2026-12-08: "the box keeps collapsing back when i click it, even with my cursor in it"). The edit's status line inside the row polls every 5 s, and the page's F14 listener redrew Coming after any request from inside a waiting plant, so the row folded and lost the words typed in it. The listener now acts on a POST only (f359-07).

## Before and after
- `/planning`
- `/planning/f359`

## Tickets
- `f359-01-edit-a-plant-again` (developer)
- `f359-02-edit-a-message-again` (developer)
- `f359-07-edited-row-stays-open` (lead: f359-05, on the same row and its browser tests, escalated from the developer after 6.8M tokens)
