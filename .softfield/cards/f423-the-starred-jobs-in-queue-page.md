# Milestone F423: Starred rows on the queue page squeeze their words into a narrow column

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f423-the-starred-jobs-in-queue-page-start`. Report: [`.softfield/reviews/f423-the-starred-jobs-in-queue-page.md`](../reviews/f423-the-starred-jobs-in-queue-page.md).
> Planted by the owner on 2026-12-24.

## Notes
The starred jobs in queue page don't display well long line of one words

## Expected outcome
A starred reply on the queue page reads like every other row: its words take the row's full width, with the ★ in front of them.

**Done when:** on a phone and on a wide screen, a starred reply's row is as wide and as short as an unstarred one with the same words, on Working now, in the list and inside a fold.

**How to test it:** star a thread with a reply waiting, wait for the runner's next pick, open `/queue` on your phone: the row shows its number, then ★ and the words on normal lines.

## What was found (2026-12-24)
- A row's `summary` is a grid of two columns, 30 px for the number and the rest for the words (`.queue-page .rows details > summary` in `factory_dashboard/static/dashboard.css`).
- On a starred row the `row` macro in `factory_dashboard/templates/queue.html` puts the ★ (`q-star`) between the two as a third child. The ★ takes the wide column and the words drop to a second line in the 30 px one, about one word per line.
- It has been so since the star came to this page (`a21437eb`, F333, Star the planning threads you care about, 15 Dec). Its test only checks that the ★ is in the row, not where.
- Only this template draws `q-star`; the desk's and the thread's stars have their own styles. No ready ticket names this template.

## Decisions
- **D1. The ★ goes inside the words,** after the "Working now" or "Runs next…" tag and before the project's plate, so every row's summary has two children again. No third grid column: unstarred rows would need a second layout or an empty gap.
- Builds on F333's star and F279's rows; adds no mechanism, so nothing becomes removable. No mock-up: a bug that restores the look the row already had.

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f423-01-star-inside-the-row-words | developer | D1 | |
