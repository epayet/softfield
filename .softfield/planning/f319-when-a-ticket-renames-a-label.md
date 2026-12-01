# F319: Rename tickets name the tests that still hold the old words

The planning thread behind F319's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-28 20:57

> When a ticket renames a label, the developer should search the tests for the old words too, because a "not in the page" check on the old label passes forever once nothing shows it. From F297's review.

## The lead, 2026-11-30 21:21

> I've drafted one small lead ticket for F319. It passes the ticket check, and nothing is queued until you approve. The idea isn't a repeat of another card. The developer had already been told to do this three times and still missed it, so the fix goes into how I write the tickets.
>
> 1. **The developer was already told, and still missed it**: Telling the developer once more won't fix this. They had the instruction three times: f297-01 itself said "update the tests that name the old labels", note 14 in the developers' notes says to search every test for the old check, and another note there says a "not in" check must follow the new name or it can't fail. They still missed three checks on the old label. The local model does what the ticket spells out and no more, so the search has to be done by whoever writes the ticket.
>    Action: The fix goes to me: before I queue a ticket that renames or removes words on a page, I search the tests for the old words. I name each test that still holds them in the ticket, with what it becomes: the "old words not shown" check turns into a check that the new words show.
> 2. **The developers' note gets wider, not longer**: The developers' notes are at their limit of 15. Note 14 already covers "search the tests for the old check" when something starts showing where it was hidden; it now covers a renamed label too, with the old label as one of its search examples.
>    Action: Part of the same ticket.
> 3. **No automatic check, for now**: A check that fails any "not in" test on words no page holds would also fail good tests: text that must never show, escaped text. This cost the review 3 lines, so two lines of guidance are cheaper. If a review finds it again after this ticket, that's the time for an automatic check, through an ADR.
>    Action: Nothing now.
>
> Proposals:
> - F319: rename tickets name the tests that still hold the old words (plan)
