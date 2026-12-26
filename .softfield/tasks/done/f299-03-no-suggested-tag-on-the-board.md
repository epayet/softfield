---
id: f299-03-no-suggested-tag-on-the-board
milestone: f299-i-want-to-be-able-to-4
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/board.html
  - factory_dashboard/templates/_partials/suggested.html
  - factory_dashboard/board.py
  - factory_dashboard/card.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_card.py
---

## Goal
The board no longer says who suggested a card: the dashed cog tag beside the key goes, for every stage. A card's page and its planning page keep saying it, as today.

## Context
Read D4 and D7 in `.softfield/cards/f299-i-want-to-be-able-to-4.md`. The picture to build is `.softfield/cards/f299-mockup/board-without-tag.html`, its Proposed.
- `factory_dashboard/templates/board.html`: the `card-suggested` span in `card_link`, and the import of `cog`, which nothing else there uses.
- `factory_dashboard/board.py`: only the tag reads `origin`, `origin_from`, `edited`, `suggested_by` and `suggested_title` on `Card`; remove them and where `_cards` fills the first three. `doc_header` stays: the fast lane reads it. Its docstring no longer speaks of who suggested the card.
- `suggester` then has one caller, `card_suggestion` in `factory_dashboard/card.py`: move it there and let it return only the long name ("F286's review", "The lead", "The Projects page", "" for the owner).
- `factory_dashboard/static/dashboard.css`: remove `.card-suggested` and its `svg` rule. Keep `--suggested`, `.from-line` and `.suggested-label`: the two other pages use them. Fix the comment above them.
- `factory_dashboard/templates/_partials/suggested.html`: `cog` stays, `from_line` draws it; its comment no longer names the board.
- In `tests/factory_dashboard/test_board.py`, `test_a_suggested_card_is_tagged_and_the_owner_s_is_not` turns into its opposite on the same cards, and `test_the_suggested_tag_s_colour_is_ink_in_both_themes` checks `.from-line` in place of the tag's rule.

## Done when
- on `/board`, cards with `**Origin:** review` (edited or not), `lead` and `projects` show no "review", "lead", "Projects page" or "edited" tag; their key, title, "growing" and "planted to build" tags show as before
- a review's card still says "F286's review suggested" with its link, and "edited by you" when edited, on its page and on its thread; the lead's still says "The lead suggested"
- nothing in `factory_dashboard/` still names `card-suggested`, `suggested_by` or `suggested_title`
- the listed `tests:` pass, and the changed board test fails without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 891
gate_failures: []
tokens: 1589694
```
