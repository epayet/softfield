# F435: Drop a memory suggestion with a reason, which the next suggestions read

The planning thread behind F435's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:15

> When I drop a memory update suggestion I want to add why I don't like it and I want the factory to improve giving suggestions using that

## The lead, 2026-12-25 09:28

> The plan is two tickets and a mock-up, both tickets checked. The mock-up hasn't been opened in a browser, because this job can't open one.
>
> 1. **Drop asks why, if you want to say**: "Drop…" opens a "Why not? (optional)" box with a Drop it button. The dropped suggestion then goes grey and shows your reason. The cost is one more press per drop, even when you give no reason. I chose this because F357, Turn down a review's idea with an optional reason, already has your approval for the same box on ideas, so both will work alike.
>    Action: Ticket f435-02, built from the mock-up
> 2. **How the suggestions improve**: Today nothing reads your drops. With this, every milestone review, planner reply and weekly report first reads your latest dropped suggestions and your reasons. It is told not to suggest them again in other words, and that no suggestion is better than a weak one. The 27 you've already dropped count too, shown as "no reason given".
>    Action: Ticket f435-01
> 3. **A lasting lesson still goes through you**: Each job reads only the latest drops, 15 for a review or a reply and 40 for the weekly report, so an old reason eventually falls off the list. When two or more reasons say the same thing, the weekly report proposes one rule or one idea from them, and you decide on it. I advise against the factory rewriting its own instructions from your reasons: one hasty reason could silence good suggestions without you seeing it.
>    Action: Part of ticket f435-01
> 4. **What was wrong with most of the ones you dropped?**: You've kept 4 of the 24 suggestions that came from milestone reviews. I can't tell why from the text, because the kept and the dropped ones are both mostly advice about testing. One line from you would help before any of this is built. Was it mostly: (a) too narrow, a lesson from one bug and not a rule; (b) true, but a job should know it without being told; (c) hard to understand; or (d) something else? My guess is (a), and I'd then suggest a rule for you to keep.
>    Action: Answer here with a letter or your own words; the plan doesn't depend on it
> 5. **The box comes after F357**: The "Why not?" box reuses the one F357, Turn down a review's idea with an optional reason, builds, so f435-02 waits for f357-02. F357 is already ahead of this card on the board. If you want this sooner, move both up. The first ticket waits for nothing.
>    Action: Nothing, unless you want it sooner
> 6. **F436 changes the same suggestion box**: F436, A memory change suggestion strikes only the top line, is about how a Change reads and what its button is called. It's a different request, so it stays its own card, and I'll plan it to fit the Drop… box drawn here.
>    Action: Answered on F436's own thread
>
> Proposals:
> - Drop a memory suggestion, and say why (mockup)
> - Drop a memory suggestion with a reason, which the next suggestions read (plan)

## The owner, 2026-12-25 09:33

> Usually too narrow or specific to one thing that happened. Especially for the engineering one, these should be principles to follow

## The lead, 2026-12-25 09:47

> The plan gains a third ticket that raises the bar for memory suggestions to principles. The mock-up and the first two tickets are unchanged.
>
> 1. **Suggestions become principles**: Your answer matches your choices: of 20 engineering lines from milestone reviews, you kept 3 and dropped 17. Every job that suggests a line now gets the same bar: take the incident out, and if what's left doesn't help someone building something unrelated, don't suggest it. The lesson then stays in the review, or becomes an idea for an automatic check. Suggesting nothing becomes the normal result. The bar covers all suggestions and is strictest for engineering.
>    Action: New ticket f435-03, which waits for nothing
> 2. **One incident is not enough for a principle**: A review looks at one milestone, so it tends to turn that milestone's bug into a rule. With this, a review must name two cards an engineering line would have helped, or suggest none. The weekly report, which reads all the week's reviews, may propose one principle from lessons that two or more of them share. The cost is that a good principle may reach you later, after its second case. A rule you state yourself ("always", "never") needs no second case. I kept engineering lines in reviews, instead of stopping them there, because three were worth keeping.
>    Action: Part of ticket f435-03
> 3. **A principle that was hiding in your drops**: At least six of the 17 lines you dropped were narrow versions of one idea: a test must be able to fail, and must check what the person really gets. Two of the three you kept, on what is drawn on a page and on "at once", are narrow versions of it too. This change replaces the first of those with the principle. For example, it also covers a test that finds a message visible but never notices its words are wrong.
>    Action: > Change (engineering): A test that something shows on a page → **A test must be able to fail:** see it fail without the change, and check what the person really gets, not a stand-in for it, because a test that passes by luck hides the bug. (owner, 2026-12-25, from F435's thread)
> 4. **Then the "at once" line can go**: The principle in point 3 covers its reason, that a test can pass by luck. You lose the specific tip to stop the clock first. Drop this suggestion if you want to keep that tip, or if you drop point 3.
>    Action: > Forget (engineering): **A test that something happens "at once" stops the clock first,**
> 5. **Your reasons are still worth having**: The new bar should cut most of the weak suggestions, so you'll drop fewer. I'd still build the "Why not?" box: it's how the factory learns about the next kind of bad suggestion, without me having to ask you as I did here.
>    Action: Tickets f435-01 and f435-02 stay as they were
>
> Proposals:
> - Drop a memory suggestion, and say why (mockup)
> - Drop with a reason, and suggest principles only (plan)
