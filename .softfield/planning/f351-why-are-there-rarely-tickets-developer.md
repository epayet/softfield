# F351: Check the difficulty scale against what tickets really took

The planning thread behind F351's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:45

> why are there rarely tickets developer difficulty above 4? scale seems heavily balanced between 2 and 4, is this biased towards my current developer capacity?

## The lead, 2026-12-03 12:39

> I answered your question from the metrics database and drafted a two-ticket plan to check the difficulty scale against real results. Nothing is queued until you approve.
>
> 1. **Yes, the 2–4 bunching follows your developer's capacity, and that's on purpose**: Of 730 developer tickets, 589 (81%) are at difficulty 2–4 and only 91 (12%) are at 5 or more. Lead tickets spread much wider: 203 of 554 (37%) are at 5 or more, some up to 10. So the scale itself isn't short. What's limited is which tickets go to the developer. The planning rules split anything Qwen is likely to fail, or give it to the lead: 'Who builds what', and the rule that a rubric score of 9 or more means split it. Qwen's coding rating is about 3–4 (3.08 after today's last game), and its first-attempt pass rate drops as difficulty rises: 78% at 1, 64% at 2, 52% at 3, 39% at 4. Each failure after the second attempt costs Claude money, so planning tickets to what Qwen can do is what keeps developer work cheap.
>    Action: Nothing to change in the splitting rule (the card's D4).
> 2. **But the scores themselves look off at 4, and nobody ever corrects them**: Above 4 the pass rate stops dropping: 56% at 5, 53% at 6, 5 of 6 at 7. If the scores were accurate, harder tickets would fail more often, not less. The likely reason is that many tickets written as 4 were really 5–6, and the 5+ tickets that went to Qwen were spelled out step by step. The rubric has a check for this: at review, the lead sets `difficulty_corrected:` when a score was clearly wrong. That has happened once in 1,284 tickets, because the review's instructions (`REVIEW` in runner/prompts.py) never ask for it. The cost: Qwen's rating and the routing both compare results against these scores. A ticket that was really a 6, written as 4, counts against Qwen as if it had failed an easy ticket. So its rating of about 3 probably understates it.
>    Action: Plan f351, tickets 01 and 02.
> 3. **Don't push developer tickets above 4 to fill out the scale**: Making the developer's tickets bigger so the spread looks even would mean more failed attempts, and since F294 each third attempt goes to Sonnet. F6 and F8 already showed it: page tickets that had to read new modules failed for Qwen every time until they were split. A narrow spread is fine as long as each score is honest. That's what this plan checks.
>    Action: Nothing.
> 4. **Past ratings won't be recalculated**: Corrections apply to games played from now on. Qwen's past rating changes stay as they were. Replaying them would be a new mechanism to gain a few tenths of a point. If the re-score in ticket 01 shows a large drift, I'll propose a replay as its own card.
>    Action: Recorded as D3 in the card doc.
>
> Proposals:
> - F351: check the difficulty scale against real results (plan)

## The owner, 2026-12-05 14:59

> the plan essentially just allows correcting difficulty after the fact, either now for a little backfill or at review time after a ticket is done. what does that really get us, it does not improve difficulty assessment over time or does it. in fact, what's the impact of getting the difficulty wrong

## The lead, 2026-12-07 20:27

> You're right that corrections after the fact change no decision, so I've dropped both of them. The revised plan instead shows each new planner job what its scores led to, at the moment it writes the next tickets. The two drafts are rewritten and pass the ticket check; nothing is queued until you approve.
>
> 1. **You're right: correcting scores afterwards doesn't make the next estimate better**: A correction made at review only changes Qwen's rating and how future games are scored. While Qwen is the only developer, that rating picks nobody. Estimates would only get better if the lead saw the gap the next time it scored a ticket, and the first plan never showed it there. It was the wrong half of the loop.
>    Action: Both corrections are dropped: the re-score of 30 past tickets, and the review correcting scores from now on.
> 2. **Wrong difficulty on a developer ticket costs nothing when it runs**: Every developer ticket goes to Qwen whatever its number, and since F294 (sending the last attempt to Sonnet) attempt 3 goes to Sonnet whatever the number too. A wrong score is paid for earlier, when the lead writes the ticket: a ticket too big for Qwen that wasn't split. That shows up as failed attempts (Qwen's first-attempt success falls from 78% at difficulty 1 to 39% at 4), a Sonnet last try at about $0.45, and sometimes an Opus escalation.
>    Action: Ticket 02 writes this into the difficulty rubric: on a developer ticket the number only decides whether to split.
> 3. **Where a wrong score does cost money: lead tickets at 4 versus 5**: Since 1 Nov, Sonnet has done 101 lead tickets at difficulty 1–4, all merged first time, for $0.19–0.46 each. Opus has done 50 at difficulty 5–7, for $3.09–3.23 each. Scoring a real 4 as a 5 costs about $2.75 more. Scoring a real 6 as a 4 puts harder work on Sonnet, and F179 found Sonnet's reviews turn up twice as many problems as Opus's on the same tickets. This 4-or-5 line is the one place where a score's accuracy matters right now.
>    Action: Ticket 02 names this cost in the rubric, and says to score from the rubric, not from the price.
> 4. **Does the real saving lie in letting Sonnet take 5s?**: Probably more than in better scoring. Sonnet merged every ticket at difficulty 4 first time, and the 25 Opus tickets at difficulty 5 cost about $80. But that decision belongs to F179 (How is Sonnet doing as an…). F179 planned to look again after 40 Sonnet tickets, and Sonnet has now done 101. I'd rather not decide it on this card.
>    Action: I'll bring the numbers to F179's thread when you plant a note on it. Nothing in this plan.
> 5. **What the plan now changes**: Every planner job gets up to 6 extra lines covering the last 60 days: Qwen's first-attempt success rate at each difficulty, and the lead tickets at each difficulty with who took them and what each cost. This is the same block that already gives the median minutes per ticket. So each new score is made with the latest results in view. It costs a few lines in every planner job's prompt. Whether it actually sharpens the scores will show in those same lines over the coming weeks.
>    Action: Tickets 01 and 02.
> 6. **The two ticket files keep their old names**: A planner job can't delete or rename a file. So 'rescore-thirty' and 'review-corrects-difficulty' now hold the new work, and each ticket's Goal says what it really does.
>    Action: None needed. If you'd rather have clean names, I'll rename them in a terminal session before you approve.
>
> Proposals:
> - F351: show the planner how its difficulty scores played out (plan)
