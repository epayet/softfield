# Milestone F455: Clean-ups from reviews: a card's doc read once, open comment boxes

> **State:** ready · **Origin:** review · **From:** F299 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: in `factory_dashboard/card.py`, `read_card_doc`, `_note` and `card_suggestion` each find and read the same card's doc; read it once and pass the text to all three, about 10 lines less. From F299's review.
- Simpler: in factory_dashboard/templates/proposal.html, let one rule in dashboard.css show an open comment box, and remove the script's lines that set its display by hand (about 5 lines saved). From F67's review.
- Simpler: in `factory_dashboard/static/idea.js`, `memoryAsk` and `memoryAskSend` build the same quoted line, and `memoryAskSend` closes the box with the same lines as `memoryAskCancel`; share one function for each, about 12 lines less. From F357's review.

## Expected outcome
A card's page and its thread read the card's file once, where they read it two or three times. On a proposal's review page, the stylesheet alone lays out an open comment box. Every page shows what it shows today.

## Done when
- in `factory_dashboard/card.py` one function reads a card's doc, and the card's page and its thread each call it once for the note and who suggested the card (f455-01)
- the script of `factory_dashboard/templates/proposal.html` sets no `display`; the comment, choice and note boxes open and close as before (f455-02)
- all gates pass

The third note is built by F432 (Clean-ups from reviews: checkpoint shadow, Ask the lead box, Plant box tests), not here: see D3.

## What I found (2026-12-27)
- **The card's doc:** `read_card_doc` reads it, then `_note` and `card_suggestion` find and read it again: three reads for a card's page. `thread_page` in `factory_dashboard/thread.py` calls `_note` and `card_suggestion` itself: two reads. Nothing else calls the three.
- **The thread can't use `read_card_doc`:** it answers None for a doc with no outcome, no Done when and no note, while the thread still says who suggested the card.
- **The comment boxes:** five lines of the page's script set `display` to flex, or clear it, right after setting `hidden`. `[hidden] { display: none !important; }` in `factory_dashboard/static/dashboard.css` already keeps a closed box closed, so one `display: flex` in `.proposal-page .comment-box` replaces them. No other script opens these boxes.
- **The third note repeats one of F432's:** from F380's review, the same two pairs of functions in `factory_dashboard/static/idea.js`. Its ticket f432-02 is ready and also adds the missing tests. The repeated code is still on main today.
- **Near it in the queue, any order works:** f447-09 moves the memory plate out of `factory_dashboard/card.py`, f456-01 changes `suggester` there; f444-02, f440-18, f448-01 and f448-02 change other parts of `factory_dashboard/templates/proposal.html`.

## Decisions
- **D1.** `_doc_text(repo, thread)` in `factory_dashboard/card.py` finds and reads the doc, "" when there is none. `_note` takes the text; `card_suggestion` takes the repo, the thread and the text. `read_card_doc` keeps its arguments and answers.
- **D2.** `.proposal-page .comment-box` is `display: flex` in the stylesheet; the script only sets `hidden`.
- **D3.** No ticket here for the Ask the lead box: f432-02 builds it. F432 isn't merged with this card, as only one line of each is the same.
- **Builds on** the stylesheet's `[hidden]` rule and `milestone_file`; no new module, setting or page. The repeated reads and the script's five lines go in the same tickets.

## Tickets
- f455-01-card-doc-read-once (developer, refactor): D1
- f455-02-comment-boxes-shown-by-one-rule (developer, refactor): D2
