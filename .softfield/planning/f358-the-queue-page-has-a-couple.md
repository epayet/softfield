# F358: The queue lists everything you sent that the runner's next pick will apply

The planning thread behind F358's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 15:43

> the queue page has a couple of 'on its way' orange dotted boxes like 'On its way · softfieldApprove plan: f349 · applied at the next pick' -- but i don't think it has everything that the runner will pick up next? i don't think it has things like stuff i've planted that will asked next or just built. could it show what the runner will pick up next too?

## The lead, 2026-12-07 20:42

> I've drafted a plan for this card. The queue page leaves out most of what you send while a job runs: plants, messages, ADR acceptances and sign-offs only appear once the runner's next pick applies them. The plan adds a bay at the top of the queue that lists everything you've sent, from any project, until that pick; the mock-up shows it with your 5 December requests.
>
> 1. **You're right: most of what you send isn't on the queue until the next pick**: The queue page shows the plan the runner saved at its last pick. A ticket takes about 33 minutes, so that plan can be that old. Until the next pick, the only sign of what you've sent is the dashed 'On its way' lines, and they show just 8 kinds of request: plan approvals, reorders, project order, try again, set aside, pause, resume and reserve. Plants, messages, send-backs, ADR acceptances, sign-offs and review-again show nowhere. On 5 December, between 15:01 and 15:43, a developer was on f350-01 and you sent 11 requests: 2 approvals, ADR 60, 2 sign-offs, 5 plants (this card among them) and a change to one plant. The queue showed only the 2 approvals. The other 9 appeared only after the 15:43 pick, the plants as planner jobs.
>    Action: The plan below: an 'On its way' bay that lists every request the runner hasn't applied yet.
> 2. **'Just built' cards already show; a plant set to build gets its own wording**: A card whose tickets are all done shows in Jobs as a 'review' job as soon as the runner has worked it out: F340 and F347 are there now. What was missing is the time before the runner sees your request. A plant you set to build will say 'a new card the lead plans; approved on its own', and a sign-off will say 'signed off; nothing runs'.
>    Action: Covered by the plan's table of words (D2).
> 3. **Show what each request becomes, not where it will land in the line**: You asked to see what the runner picks next. I'd rather not have the page guess each request's place. The runner sets the order at its pick, and F339 (the dashboard shows the runner's stored plan and orders no ticket itself) is removing the dashboard's own copy of that ordering. A guessed number would sometimes be wrong. So the rows have no number. Each says what it becomes ('the lead answers it', 'its tickets join the line'). Requests that start work come first, under 'Joins the line', and the rest follow under 'Changes, nothing runs'. Once the runner picks, they turn into real numbered rows.
>    Action: D3 in the card. If you do want a guessed place, say so and I'll add it as a later ticket.
> 4. **The bay sits at the top, and folds after 4 rows**: The bay replaces today's one-line strips, in the same place, above the fast lane and Jobs. It has a count and the words 'at the runner's next pick, after the job it is on'. After 4 rows the rest fold away, so a busy evening of planting doesn't push the line off a phone screen. Each row opens where the request lives: its thread, its ticket, or the Planning page for a plant, where you can still edit it. F355 (the queue shows what works now first) is about the row being worked on, a different request, so I haven't merged it. Whichever of the two lands second keeps the row at work above this bay.
>    Action: Mock-up `.softfield/cards/f358-mockup/on-its-way-bay.html`, drawn on the 5 December data.
> 5. **Two developer tickets, and nothing new left behind**: f358-01 makes the list of requests read every kind, with one table of words per kind; a test fails if a request kind is ever added without words. f358-02 draws the bay and removes today's strip and its CSS. They build on the code behind the Planning page's 'Coming seeds' and add no table, setting or page.
>    Action: Approve the plan to queue them.
>
> Proposals:
> - F358: the queue lists everything on its way (plan)
> - F358 mock-up: everything on its way, on the queue (mockup)
