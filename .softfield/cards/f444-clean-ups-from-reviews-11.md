# Milestone F444: Clean-ups from reviews: card page copies, review page buttons, taking a pause

> **State:** idea · **Origin:** review · **From:** F301 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in factory_dashboard/templates/milestone.html, the "How it grew" list and the three savings figures are each written twice, once for a card with a review and once without; make each one macro, about 10 lines less. From F301's review.
- Simpler: in `factory_dashboard/templates/proposal.html`, nine buttons each carry the same line that marks the review box as on its way; let one listener on the page do it for every button that sends a request, about 8 lines less. From F308's review.
- Simpler: `take_switches` in `runner/requests.py` still takes a pause and a resume of its own project during a wait, though `take_pauses` now takes every project's; leave it the reserve switches only, and drop the save-and-restore of the pause around it in `apply_owner_requests` (`runner/loop.py`), about 10 lines less. From F420's review.
