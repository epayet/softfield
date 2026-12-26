# Milestone F444: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F301 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in factory_dashboard/templates/milestone.html, the "How it grew" list and the three savings figures are each written twice, once for a card with a review and once without; make each one macro, about 10 lines less. From F301's review.
- Simpler: in `factory_dashboard/templates/proposal.html`, nine buttons each carry the same line that marks the review box as on its way; let one listener on the page do it for every button that sends a request, about 8 lines less. From F308's review.
