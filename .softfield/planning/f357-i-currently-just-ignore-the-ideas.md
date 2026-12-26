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

## The lead, 2026-12-07 23:28

> Approved by the owner on 2026-12-07: approved plan/f357: queued f357-01-turn-down-request, f357-02-turn-down-on-the-plate, f357-03-reviews-read-your-answers, f357-04-weekly-report-reads-turn-downs; F357 goes last on the board

## The runner, 2026-12-26 05:43

> f357-03-reviews-read-your-answers blocked: runner/review_job.py:129: imports runner.milestone inside a function (9 here, 7 allowed); it needs a planned move of the shared code.
> Its work is on task/f357-03-reviews-read-your-answers; its run's logs are in .softfield/var/runs/20261226-053608/f357-03-reviews-read-your-answers.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-26 05:46

> f357-03's work is finished and passed every check but one, so I've drafted a small move that goes first, then the ticket again. The ticket check's only remark is that 03 still has its copy in blocked, which the approval removes.
>
> 1. **What went wrong: my plan put the new function where it couldn't reach two names it needs**: The function that lists your last answers is in the reviews' module. It needs the names of the 'plant' and 'turn down' requests, which are in the requests' module, and that module already loads the reviews' one. To avoid the circle, the job loaded them inside its functions, twice. That made 9 such loads where the file is allowed 7, so the runner blocked it, as ADR 55 asks. Lint, types, tests and end-to-end all passed. I should have checked this when I planned it.
>    Action: Written in the card's doc, with what I ruled out: raising the allowed number, or moving the function to the milestone module, which is in the same circle.
> 2. **The fix: move the names first, then the same ticket again**: A new ticket, f357-05, moves three names down to the planner's module, where two other request names already live. Nothing behaves differently, and no other file has to change. Then f357-03 runs again. It starts over from main, but it names the commit that holds the finished work and its tests, so it mostly copies that.
>    Action: Ticket f357-05 (lead, move only), then f357-03 reworked (lead).
> 3. **One small fault in the finished work, fixed on the way**: When you plant an idea, the page adds 'From F28's review.' to your words. The first version removed that line only at the very end, so if you wrote something after it, the next review would have read it as your words. The idea's plate already removes it wherever it stands, and the review's list now has to do the same.
>    Action: Added to f357-03, with its own Done when line.
> 4. **The weekly report's ticket is corrected too**: f357-04 had two gaps that would have cost it an attempt. It didn't list the file that builds the report's prompt. It also didn't say that two projects can each have an idea called 'f1/2', so one could have hidden the other. It does the same job as before, and its difficulty goes from 2 to 3.
>    Action: f357-04 reworked. It still waits for f357-03.
>
> Proposals:
> - Move the request names first, then bring f357-03 back (replan)
