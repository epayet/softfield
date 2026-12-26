# Milestone F368: "Planted to build" on the card's page, the Milestones list and its thread

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F350 · **Edited:** no
> Planted by the owner on 2026-12-08.

## Notes
Show "planted to build" on the card's own page header and in the Milestones list as well, so a planted-to-build card reads the same everywhere it appears. From F350's review.

## Expected outcome
A card whose plan was approved on its own says "planted to build" wherever it shows, as the board does since F350: its own page carries the board's hazard stripe across the head's top and the tag after its keys, its row in the Milestones list has the tag before its title, and its planning thread's head keeps the tag beside the stamp after the "Planted to build" plate has gone. Cards approved by hand look as today.

## Done when
- `/milestones/f364-the-buttons-to-plant-stuff-should` (approved on its own on 2026-12-08) has the striped head and "planted to build"; `/milestones/f360-i-created-a-new-project-and` doesn't.
- On `/milestones`, F364's row (and F346's, F347's, F352's, F353's, F354's) has the tag before its title; F360's and F359's don't.
- `/planning/f364` has the tag beside its stamp, with or without the plate.
- The board still reads as it does, from the same one query.

## How to test
1. Open F364's page from the board: a yellow-striped top on its head and "planted to build" after the keys. Open F360's: neither.
2. Open Milestones (the board's foot link): F364's title starts with "planted to build"; F360's doesn't.
3. Open F364's planning thread: the tag sits beside "review due".
4. On a phone, the head and the list read the same; the list scrolls sideways as before.

## Decisions
- **D1 One rule, one query.** The query `_cards` runs today (F350 D1: any runner line starting with `requests.BUILT` on the card's thread, archived or not) moves into `built_cards(conn, project) -> set[str]` in `factory_dashboard/board.py`, the set of short card keys, lower case. `_cards`, `milestone_rows` (milestones.py imports board already) and the thread view (thread.py imports milestones) all call it; nothing else reads `BUILT` for the mark. Bugs are never marked.
- **D2 The card's page.** `milestone.html` uses the `card.built` it already has: `#card-head` gains the class `built` and the `card-meta` line ends with `<span class="card-built">planted to build</span>`. `#card-head.built::before` is the board's 6 px `var(--stripe)` band across the head's top (over the 6 px left edge too), as drawn in `.softfield/cards/f368-mockup/planted-to-build-everywhere.html`. No new token.
- **D3 The Milestones list.** `MilestoneRow` gains `built: bool = False`, set from `built_cards` by `_short(row.key)`. `milestones.html` puts the same `card-built` tag before the title in the Title cell; no stripe in a table row.
- **D4 The thread.** The thread view passes `built` (its thread in `built_cards`); `thread.html` adds the tag inside the `.stamp` line. The F321 "Planted to build" plate is left as it is: it says when, and how many tickets were queued, which the tag doesn't.
- **D5 The tag's look** is `.card-built` from F350, reused as is; only its margin in a table cell and a stamp is set. It always carries its words.
- **Builds on:** F350's query and `.card-built` tag, F321's `requests.BUILT` line. **Makes removable:** nothing new is added; the query moves out of `_cards` so there is still one copy.

## Before and after
- `/milestones/f364-the-buttons-to-plant-stuff-should`
- `/milestones`
- `/planning/f364`
