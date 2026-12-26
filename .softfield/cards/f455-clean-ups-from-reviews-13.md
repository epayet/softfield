# Milestone F455: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F299 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in `factory_dashboard/card.py`, `read_card_doc`, `_note` and `card_suggestion` each find and read the same card's doc; read it once and pass the text to all three, about 10 lines less. From F299's review.
