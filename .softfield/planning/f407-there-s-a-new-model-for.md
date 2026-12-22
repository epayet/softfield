# F407: Move the factory's Claude jobs to Opus 5.6 and Sonnet 5.6

The planning thread behind F407's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-22 00:42

> There's a new model for sonnet and opus, are we using them?

## The lead, 2026-12-22 00:44

> The 5.6 models came out yesterday, and nothing in the factory has used them yet. No plan needed: the card doc now has the facts, and my answer is below.
>
> 1. **Not yet: every Claude job so far ran on 5.5**: Anthropic announced Opus 5.6 and Sonnet 5.6 on 21 December, at the same prices as 5.5 (sources: https://www.macrumors.com/2026/12/21/anthropic-claude-opus-5-6/ and https://www.constellationr.com/insights/news/anthropic-launches-claude-opus-56-claude-sonnet-56). The factory records each job's exact model. The newest ones are still claude-sonnet-5-5 (a checkpoint at 00:41 UTC today) and claude-opus-5-5 (23:06 UTC yesterday). This planner job is on Opus 5.5 too. Since October that's 1,626 Opus 5.5 jobs and 364 Sonnet 5.5.
>    Action: Nothing to build.
> 2. **The switch should happen without us doing anything**: The factory doesn't ask for a version. It asks Claude Code for 'opus' or 'sonnet', and the installed Claude Code decides what those names mean. When Claude Code updates and points them at 5.6, every lead, checkpoint and planner job moves over without any change in the factory. It has happened once already: Haiku went from 4.5 to 5.5 on 7 October that way. Ratings and routing belong to 'claude-opus' and 'claude-sonnet', not to a version, so 5.6 takes over 5.5's place. One thing I couldn't check: your machine config isn't readable from a planner job, so I'm assuming it uses those short names, like the test copy does.
>    Action: Nothing to build. If you want it today rather than at Claude Code's next update, say so and I'll update Claude Code in the next terminal session. Updating software on the machine is your call.
> 3. **Don't pin the version: a fixed name would make every release a chore**: Another option is to write the exact name (claude-opus-5-6) in the config, so the factory never changes model mid-milestone. I'd advise against it: someone would have to edit the config at every release, and this card is what that looks like when nobody does. The cost of the short names is that the switch is silent. Two things cover that: each job already records its exact model, so we can compare 5.5 and 5.6 afterwards, and the notice below would tell you when it happens.
>    Action: Keep the short names.
> 4. **Tell you when a Claude model changes, rather than you having to ask**: You found out about 5.6 from the news, not from the factory. The runner already knows each job's exact model, so it can add one line to the run's report and the desk the first time a role runs on a new one: 'claude-opus now runs on claude-opus-5-6 (was claude-opus-5-5)'. It's a small lead ticket. It isn't part of this question, so it's a card of its own. Text to paste into the Plant box: "When a Claude agent's exact model changes (jobs.model, e.g. claude-opus-5-5 → claude-opus-5-6), say so once in the run's report and as a desk note, so I learn about a new model from the factory and not from the news."
>    Action: Plant the quoted text as a card if you want it.
> 5. **Compare 5.6 with 5.5 a week after the switch**: Each job is stored with its exact model, so after about a week on 5.6 one query can compare first-try merges, cost per ticket and escalations for each difficulty, against 5.5's figures above (for example Sonnet at difficulty 3: $0.58 a ticket). If Sonnet 5.6 holds up at difficulty 5, it could take more of the work that now goes to Opus at $3.61 a ticket. That would be the real saving.
>    Action: Write here once 5.6 shows up in the jobs, and I'll post the comparison on this thread.
> 6. **F363, 'todo: thinking effort used and try new model', may overlap**: You planted F363 on 6 December, before 5.6 existed, so its 'new model' probably meant something else, and I haven't merged the two. If it meant 'move to the next Claude model', this card answers that half, and F363 keeps only the thinking-effort half.
>    Action: Tell me if F363 meant this, and I'll trim it to thinking effort.

## The owner, 2026-12-22 07:30

> Did this use planner use the latest? Have jobs used the latest by now?

## The lead, 2026-12-22 07:31

> I checked the jobs table just now: no planner or job has used 5.6 yet. The card's facts are updated.
>
> 1. **This planner ran on Opus 5.5, not 5.6**: Both planner jobs on this thread ran on Opus 5.5. The first one, at 00:43 UTC, recorded claude-opus-5-5. This one also reports claude-opus-5-5 as its model. Its row in the jobs table stays empty until the job ends, which is why the table shows no model for it yet.
>    Action: Nothing to build.
> 2. **No job has used 5.6 yet**: Since 5.6 came out (yesterday evening, 20:58 UTC), every Claude job ran on 5.5. That's 21 Opus jobs (the last one F333's review at 07:15 UTC), 12 Sonnet jobs (the last one a lead ticket for F333 at 07:08) and 3 Haiku jobs. Nothing has moved since my last reply.
>    Action: Nothing to build.
> 3. **The likely cause is that Claude Code on your machine hasn't updated yet**: The factory asks Claude Code for 'opus' or 'sonnet', and the installed Claude Code decides which version that means. So the installed Claude Code still points those names at 5.5. Either it hasn't updated itself since yesterday, or the version that moves them to 5.6 isn't out yet. A planner job can't run 'claude --version', so I couldn't tell which. Waiting costs nothing: the switch will happen by itself. Updating now gets 5.6 today, but it changes the model in the middle of whatever is running. That's harmless, because every job records its model.
>    Action: Your choice. Recommendation: update now. In your next terminal session, run 'claude update' (or let me do it there), then check the next job's model. If you'd rather wait, nothing needs doing.
> 4. **The notice from my last reply would have answered this for you**: You had to ask twice to learn the version. The one-line notice I suggested last time, 'claude-opus now runs on claude-opus-5-6', would have told you on the desk the first time a job used it. It still isn't planted.
>    Action: If you want it, plant: "When a Claude agent's exact model changes (jobs.model, e.g. claude-opus-5-5 → claude-opus-5-6), say so once in the run's report and as a desk note, so I learn about a new model from the factory and not from the news."

## The owner, 2026-12-22 09:25

> i've updated claude now. would there be a way to know when my claude has major versions out of date to tell me i should update? or could updates happen automatically perhaps? it updates often and lots are minor, so i wouldn't want to be alerted please update for small things. but this is a big change

## The lead, 2026-12-22 09:44

> Your update worked: Opus jobs, this reply included, have run on Opus 5.6 since 09:26 UTC. Updates can be automatic, so I've drafted a small plan with two tickets.
>
> 1. **Your update worked**: All five Opus jobs finished since 09:26 UTC ran on Opus 5.6, and Claude Code went from 2.1.349 to 2.1.355. Opus 5.6 and Sonnet 5.6 need 2.1.354 or later (https://code.claude.com/docs/en/model-config), which is why the factory stayed on 5.5. No Sonnet job has run since your update, so Sonnet 5.6 isn't confirmed yet.
>    Action: Nothing to do.
> 2. **Make updates automatic, rather than telling you to update**: Claude Code is meant to update itself, and your version did move several times this month. But it then stayed on 2.1.349 for six days, while at least three newer versions came out. Its docs don't say whether it updates during the background jobs the factory runs (https://code.claude.com/docs/en/setup). So the factory would run Claude Code's own update once a day, silently. An alert would leave you a chore the factory can do itself.
>    Action: Ticket f407-01, for the lead. One setting turns it off.
> 3. **You'd hear about big changes only**: The version number can't tell us what is big: 5.6 arrived in 2.1.354, which looks like any small update. What matters to you is a new model. So the first time an agent runs on one, you get a single phone notification and a line in the run's report, such as 'claude-sonnet now runs on claude-sonnet-5-6 (was claude-sonnet-5-5)'. This replaces the separate card I suggested planting earlier.
>    Action: Ticket f407-02, for the lead. No need to plant that text.
> 4. **If updates stop working, the desk tells you**: One failed try, such as no internet, is only a line in the console. If no update has worked for three days, one item appears on your desk, and it clears itself when an update works again. That way you don't silently fall behind again.
>    Action: Part of ticket f407-01.
> 5. **The risk: a bad release arrives by itself too**: A faulty Claude Code version could make jobs fail until it is fixed or you go back to the previous one. Claude Code has a 'stable' channel that runs about a week behind and skips releases with major problems, but new models can reach it late. I recommend staying on the latest: you want new models quickly, and each job's log already records the version it ran on, so a bad one can be traced. The factory follows whichever channel you have set.
>    Action: Stay on the latest channel. Say so if you'd rather have stable.
>
> Proposals:
> - Claude Code updates itself daily, and you hear only about new models (plan)
