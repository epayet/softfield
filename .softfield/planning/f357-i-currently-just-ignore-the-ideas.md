# F357: Turn down a review's idea, with an optional reason the next reviews read

The planning thread behind F357's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 15:43

> I currently just ignore the ideas from the reviews that I don't think are worth it. I wonder if i should have a button to dismiss and say why i don't want it optionally if that help the factory learn about ideas i like and the ones i don't?

## The lead, 2026-12-07 20:37

> I've drafted a plan for F357 on `plan/f357`: a mock-up, the card's decisions and four tickets, which pass the ticket check. Nothing is queued until you approve.
>
> 1. **Yes, it's worth a button: today silence tells the factory nothing**: The reviews have written 81 quoted ideas in 49 reports, and 47 plant requests name one, so you've left about 40% alone. A plate you leave alone could mean you haven't read it, not now, or never, and the next review can't tell which. Both of F343's ideas are still open today: the 'Working now' tag opening the job's page, and a gate refusing a branch that changes none of its tests.
>    Action: The plan below: a turn-down request, a button on the plate, and the reviews reading your answers.
> 2. **What you press: 'Turn down…', with the reason optional**: After Edit first there is a 'Turn down…' fold, like the proposal's 'Reject…'. It opens a one-line 'Why not? (optional)' box and a Turn it down button. The plate goes on its way at once (dashed orange edge). After the runner's next pick it becomes one quiet plate: 'Turned down', your reason quoted, the idea's words greyed and struck. It uses grey and the usual lines only, no red, because turning an idea down is an answer, not a failure. The Plant buttons move into a 'Plant after all…' fold, so you can still change your mind: your latest answer is the one that counts.
>    Action: Mock-up .softfield/cards/f357-mockup/turn-down.html, with Today and Proposed on F343's real review.
> 3. **The learning is in what the next review reads, not in the button**: A button alone teaches nothing. What matters is that every review after it gets your last 20 answers to ideas, newest first, before it writes 'What next'. Those are ideas you planted (in your own words when you changed them, which says a lot about your taste too) and ideas you turned down, with your reason or 'no reason given'. It's about 20 short lines in the brief, a few cents per review.
>    Action: Ticket 03 (lead): idea_answers in runner/review_job.py and a new field in the REVIEW brief.
> 4. **Lasting taste belongs to F180, The factory's memory, not to a second store**: I'd push back on building a separate 'ideas you like' store here. F180, The factory's memory: what it learns, where it keeps it, how you shape it, is already planned to hold lasting rules you approve. Its weekly report suggests Remember lines for you to keep or drop. So this card only records answers, and the reviews read them. When the same reason comes up twice in a week ('not another gate'), the weekly report may turn it into one Remember line for you to keep or drop.
>    Action: Ticket 04 (lead, stretch): waits for f180-08, the weekly report's memory suggestions. Set it aside if you'd rather keep the two cards apart.
> 5. **The risk: reviews going quiet on a whole area**: A reviewer that reads 'no more gates' could stop suggesting anything in that area, including something you'd want. The brief says a reason applies to ideas like the one you turned down, not to a whole area, and never to a security finding, which never becomes an idea anyway.
>    Action: In ticket 03's Done when.
> 6. **Ideas you never answered stay neutral, and there's no backfill**: An unanswered idea is not counted as turned down, because you may simply not have read it yet. The roughly 34 open ideas in older reviews stay as they are. Turn any of them down from its plate if you want the factory to learn from it.
>    Action: Nothing.
> 7. **Who builds it**: 01 and 03 are mine, because runner/ and the dashboard's requests.py are protected. 02, the plate, goes to a developer: it follows F302's Edit first in the same partial and the same tests. 04 is a small stretch ticket. No new table, setting, job kind or colour, just one new request type. Three tickets at about 33 minutes each.
>    Action: 01 → 02 and 03; 04 after 03 and f180-08.
> 8. **Pages the review will take pictures of**: The card doc's 'Before and after' lists F343's thread and its card page, where the plate shows today.
>    Action: Nothing to do.
>
> Proposals:
> - Turn down a review's idea, and the reviews read your answers (plan)
> - F357 mock-up: turn down a review's idea, and say why (mockup)
