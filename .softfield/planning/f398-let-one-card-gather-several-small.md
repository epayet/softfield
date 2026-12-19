# F398: Simpler lines from reviews gather on one clean-up card, three at a time

The planning thread behind F398's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-16 10:12

> Let one card gather several small "Simpler" notes from reviews of the same project, so a one-line clean-up doesn't need its own plan, run and review. From M50's review.

## The lead, 2026-12-16 12:44

> I've drafted the plan for F398: the card doc, a mock-up of the review plate, and two tickets. Both tickets pass the ticket check; I didn't open the mock-up in a browser.
>
> 1. **Why this is worth doing: one-line clean-ups cost a full card each, and they chain**: 33 cards so far came from a review's Simpler line: 15 on Softfield, 18 on travel-companion. Most are one ticket of 6 to 60 lines, and each costs about $0.85 in Claude jobs (M33 cost $0.67 for 6 lines, M50 $0.82 for 10), plus one sign-off from you. They also feed each other: a clean-up's own review writes new Simpler lines. M44's review gave M49 and M50, and M49's gave M51. With gathering, those three would have been one card. The money saved is small, about $1.70 per three lines; the bigger win is two fewer sign-offs for you.
>    Action: The plan below.
> 2. **How it works: one open clean-up card per project, built when it holds three lines**: When you plant a Simpler line, it goes as a bullet onto the project's open idea card, titled "Clean-ups from reviews", with no lead job. The third line sends that card to the lead to plan and build, the way "Plant and build" does today, and the fourth line starts a new card. I picked three because M44's and M49's lines would have made a full card within one morning. A card stuck at one or two lines stays an idea on the board, and you can send it from its thread whenever you like.
>    Action: Tickets f398-01 and f398-02.
> 3. **The plate shows one button instead of three**: With three buttons, "Plant", "Plant and ask the lead" and "Plant and build" would all do the same thing for a Simpler line, which is confusing. So a Simpler plate shows "Add to clean-ups" and "Edit first", with a line saying when the card goes to the lead. Once added, it reads "M52 Gathered · open its thread". Every other idea keeps its three buttons. The mock-up uses M44's two real lines.
>    Action: Mock-up clean-up-plate.html; ticket f398-02 builds it.
> 4. **Should three lines start the build, or only you?**: My recommendation is three lines, sent on their own. You already said yes to each line when you pressed Add, and it keeps the line running without you watching. The other choices: (a) wait for five lines, which means fewer reviews but each line waits longer; (b) never build on its own, so the card waits on the board until you send it, which adds a step for you on every batch.
>    Action: If you pick another option, I change the GATHER constant or remove the automatic build in f398-01.
> 5. **The planner plans a clean-up card one way every time**: One sentence in the planner's brief: one developer ticket per line (two lines on the same file share a ticket), each marked refactor: true when it keeps the behaviour, so the "tests fail on main" check doesn't escalate it as it did M34 (F366, A ticket marked as a refactor skips the "tests fail on main" check). No mock-up, and Done when is each line's change.
>    Action: Part of f398-01.
> 6. **No ADR: this changes how lines are grouped, not the rules**: ADR 52 already says what a Simpler line is, and ADR 57 how a plant builds on its own. This only lets three lines share one card, and adds a constant and a card title, with no new table or setting. Nothing becomes removable: every other idea keeps its three Plant buttons. If you'd rather see it as a workflow rule, I'll draft an amendment to ADR 52.
>    Action: Nothing, unless you want the ADR.
> 7. **It builds on F377, A review's Simpler: line plants on the board whose code it names**: F377's first ticket already sends a Simpler line to the review's own project, so lines gather on the right board. Its second ticket, which is ready, edits the review brief in runner/prompts.py, a file f398-01 also changes. The board's order runs F377 first, so the two don't clash.
>    Action: None: the board's order handles it.
>
> Proposals:
> - F398: Simpler lines gather on one clean-up card (plan)
> - F398 mock-up: a Simpler line gathers into one clean-up card (mockup)
