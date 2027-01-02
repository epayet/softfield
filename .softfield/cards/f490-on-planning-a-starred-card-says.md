# Milestone F490: A starred card says it once on Planning: the heading and its star button

> **State:** ready · **Origin:** review · **From:** F440 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Expected outcome
On the Planning desk, "★ Starred" is written once, as the heading over the starred rows. Each starred row starts with its title and keeps its star button, its pink side and its pink tint.

## Done when
- a starred row has no "★ Starred" of its own, in To sign off and in Your answers wanted
- on a wide screen, a starred row with only a title and its words is one line, as the other rows are
- starring and unstarring a card work as before

## Decisions
- **D1, the stamp goes and nothing replaces it.** This reverses one part of F333's D4 (star the planning threads you care about), which gave a starred row a stamp as well as the heading and the button. The pink side and tint stay: they are colour, not words.
- **D2, only the desk changes.** A conversation's own page says "★ Starred" once, on its button, and the Queue page marks a starred reply with one ★.

## Tickets
| Ticket | What | Who |
|---|---|---|
| f490-01-starred-said-once | the stamp off the desk's starred rows | developer |

## Facts found
Read on 2027-01-02.
- **Still needed:** `factory_dashboard/templates/planning.html` draws the heading (`data-split="starred"`), the stamp (`star-stamp`) and the button (`star-btn`). F440's review found the repeat and nothing has changed it since.
- **The heading is always there** when a row is starred: the template draws it whenever the group has `starred_items`.
- **Why the rows get shorter:** F440's one-line rule in `factory_dashboard/static/dashboard.css` skips a row that holds anything beside its title and words, and the stamp counted. Five of today's six starred rows become one line on a wide screen; the sixth has open proposals.
- **The button says more than its star to a screen reader:** its label is "Unstar" and the card's title, so the word isn't lost there.
- **The stamp is asserted in three test files,** `test_planning.py`, `test_blocked.py` and `test_coming.py`; the ticket names each test.

## Before and after
- `/planning`

## Notes
On Planning, a starred card says "Starred" three times: in the group's heading, on its row and on its star button. Keep the heading and the button.
