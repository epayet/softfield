# Milestone F444: Clean-ups from reviews: card page copies, review page buttons, taking a pause

> **State:** ready · **Origin:** review · **From:** F301 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in factory_dashboard/templates/milestone.html, the "How it grew" list and the three savings figures are each written twice, once for a card with a review and once without; make each one macro, about 10 lines less. From F301's review.
- Simpler: in `factory_dashboard/templates/proposal.html`, nine buttons each carry the same line that marks the review box as on its way; let one listener on the page do it for every button that sends a request, about 8 lines less. From F308's review.
- Simpler: `take_switches` in `runner/requests.py` still takes a pause and a resume of its own project during a wait, though `take_pauses` now takes every project's; leave it the reserve switches only, and drop the save-and-restore of the pause around it in `apply_owner_requests` (`runner/loop.py`), about 10 lines less. From F420's review.

## Expected outcome
The card page writes its stages list and its savings figures once each, one listener marks the review page's box as on its way, and a pause or a resume is taken in one place in the runner. Every page looks and answers as it does today, and so do Pause and Resume.

## Done when
- the stages list and the three savings figures are each written once in the card page's template, and both kinds of card draw what they drew (f444-01)
- the class that marks the review box is added in one place, and each of the nine buttons still shows "On its way" at the press (f444-02)
- only `take_pauses` takes a pause or a resume while the factory runs, and `take_switches` takes the reserve switches alone (f444-03)
- all gates pass

## What I found (2026-12-26)
- **Card page:** in `factory_dashboard/templates/milestone.html` the two `ol.grew` lists are the same, and so are the three `stat` figures. What is around them differs: a section or a fold, and `id="savings"` on the section or on the figures' own box. `code_row` in the same file is already a macro shared by both kinds of card.
- **Not a copy:** `factory_dashboard/templates/project.html` has three savings figures too, with other words.
- **Review page:** the nine buttons in `factory_dashboard/templates/proposal.html` are Send back, Accept ADR, Approve plan, Approve (a merge), Plant it, Approve first, Reject, Refresh against main and Set aside. The last two also disable themselves. All nine are inside `aside.dock-host`; the Approve ones are redrawn by a poll, so a listener on each button would be lost.
- **The order matters:** `factory_dashboard/templates/base.html` listens for `htmx:before-request` on the document and leaves alone a button its page has already hidden. The page's listener must run first, so it sits on the dock, not on the document.
- **Not to mark:** the Add a note form and the polls (`#approval`, the answer in `#review-status`) send from the dock too, and none is a button with `hx-post`.
- **Pauses:** `apply_owner_requests` in `runner/loop.py` calls `take_pauses`, which serves this project among the others and ends with `sync_pause`. The `take_switches` call after it finds no pause left, so the save-and-restore and the second `sync_pause` do nothing.
- **The other caller:** `_five_hour_switched` in `runner/waits.py`, for a wait held by the owner's share of the 5-hour window. Nothing sets that hold any more: `claude_hold` always answers `five_hour=False` since ADR 50. So no real wait loses its pause.
- **The other waits** (a limit's) take no request today; bug-02-limit-wait-takes-requests makes them call `apply_owner_requests`, which takes pauses through `take_pauses`.
- **One test pins the old behaviour:** `test_the_pause_and_resume_requests_are_taken_during_a_wait` in `tests/runner/test_requests.py`. It changes, so f444-03 isn't marked as a refactor.
- **Near it in the queue:** f439-01 (F439, Clean-ups from reviews: Sign off button, the lead's messages, Agents filter) changes another part of the card page; f243-01 (F243) changes how `take_switches` treats two pulls of one switch; f211-04 (F211) adds a button to the review page, which the listener covers. Any order works.

## Decisions
- **D1.** Two macros in `factory_dashboard/templates/milestone.html`, beside `code_row`: one draws the `ol.grew` list, one the three `stat` figures. Each caller keeps its own wrapper, ids and conditions.
- **D2.** One listener for `htmx:before-request` on `.dock-host`, in the page's script: when the sender is a button that posts to `/requests`, `#actions` gets `on-its-way`. The nine lines go. Refresh against main and Set aside keep `this.disabled = true` on the button.
- **D3.** `take_switches` takes the reserve switches only, and `_STATE_ONLY` goes. While paused, `apply_owner_requests` takes the switches and returns; the pause's own end stays with `take_pauses` and `sync_pause`.
- **Builds on** what is there; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f444-01-card-page-pieces-written-once (developer, refactor): D1
- f444-02-one-listener-marks-the-review (developer, refactor): D2
- f444-03-a-wait-takes-the-switches-only (lead, as `runner/` is protected): D3
