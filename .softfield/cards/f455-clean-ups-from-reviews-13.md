# Milestone F455: Clean-ups from reviews: a card's doc read once, open comment boxes

> **State:** idea · **Origin:** review · **From:** F299 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in `factory_dashboard/card.py`, `read_card_doc`, `_note` and `card_suggestion` each find and read the same card's doc; read it once and pass the text to all three, about 10 lines less. From F299's review.
- Simpler: in factory_dashboard/templates/proposal.html, let one rule in dashboard.css show an open comment box, and remove the script's lines that set its display by hand (about 5 lines saved). From F67's review.
- Simpler: in `factory_dashboard/static/idea.js`, `memoryAsk` and `memoryAskSend` build the same quoted line, and `memoryAskSend` closes the box with the same lines as `memoryAskCancel`; share one function for each, about 12 lines less. From F357's review.
