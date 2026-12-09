# F376: Tell the planner and lead tickets who has the web and who doesn't

The planning thread behind F376's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-09 08:08

> factory suggestion: Tell the planner that a headless lead ticket has no web search, so anything it must look up online goes into the ticket while planning. From M2's review. -- me: this was on purpose I think? is it clear to the planner and the lead what they can and cannot do tho?

## The lead, 2026-12-09 09:27

> I've drafted a small plan: you're right that the lead ticket's missing web was on purpose, but the planner is never told about it. One ticket fixes that.
>
> 1. **Yes, it was on purpose**: ADR 33, The planner can search and read the web, item 3, gives the web only to planner jobs. Developers, lead tickets, checkpoints, escalations and reviews don't get it, because they build from a ticket and the web only adds risk: a page can carry instructions. Developers are also refused it in runner/templates/opencode.json. I'd keep it that way.
>    Action: Nothing: the rule stays.
> 2. **But it isn't clear to the planner**: The planner's brief has one line about the web (_WEB in runner/planner.py), and it only says what the planner can do: 'You may search and read the web'. Nothing tells it the tickets it writes will run without the web. So a plan can say 'use the current API of X' and leave the looking-up to a job that can't do it. That's the gap the review found.
>    Action: Add one sentence to that line: nothing else the factory runs has the web, so any fact a ticket needs from a page (a version, an API's shape, a price) goes into the ticket's Context while planning, with its link.
> 3. **Nor to a lead ticket**: A lead ticket's brief (LEAD_TICKET in runner/prompts.py) doesn't mention the web at all. The first it learns of it is a refused search, and then it may guess from memory. A wrong guess is worse than stopping.
>    Action: Add one sentence: you have no web; if the ticket needs a fact from a page that it doesn't give, change nothing and say which fact. This uses the 'can't be done as written' route it already has.
> 4. **Developers are already covered**: Their tickets already carry every fact they need: the ticket rules say to paste in any fact no file holds. Once the planner follows point 2, that includes facts from the web. Writing 'no web' into the developer's brief would only make its prompt longer, and long prompts are where the local model drops instructions.
>    Action: Nothing.
> 5. **No ADR needed**: Both sentences only write down what ADR 33 item 3 already decided. No job gains or loses a tool.
>    Action: One lead ticket (runner/ is protected), about 20 minutes.
>
> Proposals:
> - F376, the planner and lead tickets know who has the web (plan)
