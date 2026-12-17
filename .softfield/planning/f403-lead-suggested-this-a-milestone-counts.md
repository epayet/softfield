# F403: Count a milestone's done tag only under its full key

The planning thread behind F403's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-17 09:42

> lead suggested this:  A milestone counts as signed off from a <key>-done tag even when the tag is from another milestone with the same key: coucou's F1 never gets its review because coucou still carries the old factory's f1-done tag from before the split (F2 and F3 would hit it too). Only count a tag whose commit holds the card's doc, and never give a new card a key that already has a -done tag. -- i'm not entirely convinced, but fix it and keep it simple

## The lead, 2026-12-17 10:21

> I drafted one lead ticket for F403. It is simpler than both of the old suggestion's checks, and it fixes coucou's F1 along with any later F2 or F3.
>
> 1. **Why coucou's F1 never gets its review**: The check for whether a milestone is signed off accepts two tags: one with the card's full key (`f1-retire-docs-backlog-md-a-lead-done`) and one with only the short key (`f1-done`). coucou still has the old `f1-done` tag from Softfield's own F1, from before the split. So its new F1 counts as signed off, and its review is skipped. The short-key tag was accepted since 3 October (f4-15), before a short key could be resolved to its full name from the doc.
>    Action: Ticket f403-01
> 2. **Simpler fix: only the full key's tag counts**: You had doubts about the suggestion, and I'd drop both of its checks. A sign-off always writes 'Status: done' into the card and tags `<full key>-done` in the same commit, so the full-key tag is enough to tell the two F1s apart. The check that 'the tag's commit holds the card's doc' could reject real old sign-offs, because docs have moved folders and been renamed since then. Skipping keys that already have a done tag would add a git call to every plant and leave gaps in the numbers, and after this fix it would catch nothing. Softfield's own F1–F3 still count, because their docs are named `f1.md` and so on, and their full key is the short key.
>    Action: Ticket f403-01: one change in the function that checks a sign-off (`signed_off` in runner/milestone.py), with tests
> 3. **Don't delete coucou's old tag by hand**: Deleting `f1-done` in coucou would fix F1 only, and it removes the old factory's history. A coucou F2 or F3 would hit the same old tags. The code fix covers all of them.
>    Action: Nothing
> 4. **coucou's M6 gets its answer here**: coucou's M6 asks why F1's review never starts after its last ticket merged, and this card is the answer. It belongs to another project, so it isn't merged here. Once f403-01 is on main, F1's review starts at the runner's next pick.
>    Action: After f403-01 merges, close coucou's M6 from its thread with a pointer to this card
> 5. **No mock-up**: No page changes its layout. coucou's F1 simply moves on to review the way any card does.
>    Action: Nothing
>
> Proposals:
> - F403: a milestone's done tag counts only under its full key (plan)
