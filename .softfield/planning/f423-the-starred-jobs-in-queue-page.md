# F423: Starred rows on the queue page squeeze their words into a narrow column

The planning thread behind F423's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 09:43

> The starred jobs in queue page don't display well long line of one words

## The lead, 2026-12-24 12:16

> It's a real bug with a small fix: one developer ticket.
>
> 1. **Why starred rows break**: Each row on the queue page has two columns: a narrow one for the number and a wide one for the words. On a starred row the ★ was added as a third piece, so it takes the wide column and the words drop underneath into the narrow one, about one word per line. It has been like this since the star reached this page on 15 December (F333, Star the planning threads you care about); its test only checked that the star was there, not where. I found this by reading the page's code; I haven't seen it in a browser.
>    Action: One small developer ticket moves the ★ in front of the words, inside the wide column. Starred rows then read like the others, and the test checks the star's place.
>
> Proposals:
> - Starred rows on the queue page use their full width (plan)
