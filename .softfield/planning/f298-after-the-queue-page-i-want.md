# F298: History: what ran, card by card, with the meter and the reason at each pick

The planning thread behind F298's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-02 08:19

> or playback? also i find the what happened section on th eoverview hard to read. it'd be good to see the state of claude meter at the beginning of each ticket playback and some way to undertand why that ticket was prioritised at that point. also whenever there was a checkpoint, a failed attempt a direction, a sonnet take over a copilot prereview etc, which job ran all of that is not clear on the overview page, maybe that's fine but the history/playback page could be more thorough

## The lead, 2026-12-03 07:40

> I've drafted a History page that shows what ran, in order, and why: a mock-up (Today and Proposed, from last night's real jobs), the card's Decisions, six tickets, and a bug ticket for something I found while looking.
>
> 1. **Call it History, with Play as its playback**: I'd name the page History and give it a Play button: that button is your playback. Naming the whole page Playback would clash with the floor's Replay bar on the Overview, so there would be two things called replay that show different things. The page is the queue's reverse. The Queue lists the next job first; History lists the last thing that happened first.
>    Action: The mock-up and plan below (D1, D5).
> 2. **While you were away: one line per card, not one row per ticket**: Here is why it reads badly today. Since 20:00 it shows 15 rows, each with a ticket's long goal. It counts '5 failed attempts' but doesn't say which tickets had them. Reviews, probes and Sonnet taking over don't show at all. Proposed: one line per card, e.g. 'F123, Projects page: drag projects into order · 3 merged · f123-02: qwen ran out of time twice, Sonnet finished it · 03:43–07:21 · $4.93'. Below the lines, a link to the History. The goals move to the History page.
>    Action: Ticket f298-04 (developer).
> 3. **The Claude meter when each ticket was picked: the data is already there**: The runner has stored every meter reading: 1,370 for Opus alone. So each ticket can open with a plate showing Claude's 5-hour and week meters, and Copilot's month, as they stood at its first job. Example: f321-01 started at 00:27 with the 5-hour window at 4% (it had just reset) and the week at 70%. Older history works too.
>    Action: Ticket f298-03 (developer), drawn as the 'When it was picked' plate in the mock-up.
> 4. **Why that ticket then: the runner doesn't keep it yet**: The Queue page's 'what drives the order' is only the latest plan: each pick overwrites it. Nothing remembers why a past job went when it did. Each job does keep why its agent was chosen ('claude-sonnet takes attempt 3 in the direction's place: week 74% used'), and History shows that. The pick reason has to be recorded from now on: the plan's sentence, the line's reason, and up to three lines above it that waited. Older jobs will say 'not recorded then'. In the mock-up the 'Why then' lines are example wording; everything else is real.
>    Action: Ticket f298-01 (lead: the runner's code is protected), which records it on each job.
> 5. **Who ran the checkpoint, each attempt, the direction, Sonnet's take-over, the pre-review**: The jobs table already records all of it, each job with its agent and why that agent. History lays it out in chapters. A chapter is one card's jobs that ran one after another, so the page follows the real order of the night. Inside a chapter, jobs sit under their ticket. Checkpoints, pre-reviews and reviews belong to the card, not to one ticket, so they appear between the tickets at the time they ran. Agreed that the Overview doesn't need all this: the full detail lives on History.
>    Action: Ticket f298-02 (developer): the page, its chapters and one line per job.
> 6. **History replaces the Timeline page**: The Timeline page shows the same jobs: an untitled chart by agent and a plain table where a review reads '–', with no card, no meter and no reason. Keeping both would give you two pages for one history. I recommend that /timeline redirects to /history and its code, chart and tests go. The Jobs page stays as the plain list of every job.
>    Action: Ticket f298-05 (lead, because it deletes files).
> 7. **Play goes last, as a stretch ticket**: The list already answers your questions without Play. Play steps through the jobs oldest first, opens each card's chapter and puts a ring around the job it is on. You can try it in the mock-up. It is built last, so the useful parts ship first.
>    Action: Ticket f298-06 (developer, stretch).
> 8. **Your messages waited about a day while tickets ran**: I found this while gathering the data, and it is the kind of thing History will make visible. Your messages on F298, F340 and F341 were queued on 2 Dec at 08:19, and F342 to F345 on 3 Dec at 00:04. None ran until 07:23 to 07:30 this morning, while softfield ran ten tickets and five reviews. Planner replies are supposed to go before every ticket. They started minutes after you sent the projects' order. The stored data doesn't show the cause, which is exactly the gap f298-01 closes. bug-66, 67 and 68 deal with pauses and resumes, not this.
>    Action: Ticket bug-69 (lead): find the cause, name it, and fix it with a test that fails without the fix. It is in this plan, so it is queued when you approve.
>
> Proposals:
> - History page and a shorter While you were away (mockup)
> - F298: History, what ran in order and why (plan)
