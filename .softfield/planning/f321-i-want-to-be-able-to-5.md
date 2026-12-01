# F321: Plant and build: the lead plans it and approves it on its own

The planning thread behind F321's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-30 22:27

> I want to be able to plant and accept plan without asking the lead. Full trust. I plant and it turns into tickets without me accepting, I can still look at that conversation though. From planning myself or suggestions from reviews. Currently I can plant or plant and ask the lead I want another one. Maybe plant and grow or plant without asking the lead not sure about the name

## The lead, 2026-11-30 22:31

> I've drafted the plan for a third button: the lead plans the idea, then the runner approves the plan without waiting for you. There's ADR 57, a mock-up, and two tickets. Both tickets pass their checks except one thing: they need ADR 57 accepted first.
>
> 1. **What "full trust" does**: A third button, "Plant and build", next to "Plant and ask the lead" and "Plant". It goes on the Plant box in Planning and on every idea a review suggests. The lead still reads the code and writes the tickets, because your note alone can't become a ticket that passes its checks. Then the runner presses Approve for you, using the same approval as your button, with the same checks. Nothing lands on your desk and a notification tells you it was approved. The thread keeps the whole conversation and says "Planted to build", with when it was approved.
>    Action: ADR 57 items 1 and 4; ticket f321-01 for the runner, f321-02 for the buttons and the thread's label.
> 2. **Where I push back: some plans still wait for you**: I don't think full trust should cover ADRs. Only you can accept an ADR, and ADRs are where security, privacy, data loss and architecture end up: the things you said you want to be asked about. So a "Plant and build" plan stops and waits on your desk, saying why, when it drafts an ADR, would merge it into another card as a repeat, or fails its approval (a ticket failing its checks, or a clash with main). The lead won't ask you questions on these plans: it decides with its own recommendation. If a question point slips through anyway, the plan waits for you as a safety net. Everything else goes through without you.
>    Action: ADR 57 item 2. If you want ADRs approved without you too, say so, but that would mean changing who accepts ADRs, and I recommend against it.
> 3. **The name**: I recommend "Plant and build": it says where the idea ends up, which is tickets being built. "Plant and grow" fits the garden words but doesn't say it skips your approval. "Plant without asking the lead" is wrong, because the lead still plans it; what gets skipped is your approval. Another option is "Plant and trust the lead". The drafts use "Plant and build".
>    Action: Choose: Plant and build (recommended), Plant and grow, or Plant and trust the lead. If you pick another name, I'll rename it in the mock-up and tickets.
> 4. **Trust covers the first reply only**: The lead's first plan is approved for you. Anything after it waits for your Approve as today: a message you write on the thread later, the lead's look at a blocked ticket, or a rework of the plan (a replan). That way one press never signs off on changes you didn't plant.
>    Action: ADR 57 item 3.
> 5. **Hidden cost: it saves you a tap, not time in the line**: 156 tickets are ready, about 125 hours of work at 48 minutes each. An approved card joins at the end of the board, like any approved plan. Approving it for you won't make it run sooner, but you can still drag it up the board.
>    Action: Nothing; ADR 57 item 6.
> 6. **Mock-ups get built without you seeing them first**: A card that changes a page still gets its mock-up, as the picture the tickets build from. With full trust, though, you'd first see it in the milestone review's before and after pictures, not before the work starts. I think that's acceptable, since it's what you asked for. The alternative is to hold any plan with a mock-up, but that would hold most dashboard ideas.
>    Action: ADR 57 item 5 and Consequences.
> 7. **Mock-up**: It shows Today and Proposed for three things: the Plant box, a review's idea (F290's idea 1), and the card's thread in two states, "Planted to build" and "held for you". The new button is plain with a hazard stripe on its edge (decoration, not a status colour). "Plant and ask the lead" stays the yellow button, as F197 (Plant and ask the lead comes first and yellow) decided.
>    Action: Mock-up .softfield/cards/f321-mockup/plant-and-build.html; f321-02 builds it.
> 8. **Order: accept ADR 57, then approve the plan**: Both tickets depend on ADR 57, so Approve plan is refused until you accept it. f321-01 is a lead ticket because runner/ is protected. f321-02 is a developer ticket and runs after f321-01.
>    Action: Accept ADR 57, then Approve plan.
>
> Proposals:
> - ADR 57: Plant and build: a plan the owner trusts is approved on its own (adr)
> - Mock-up: Plant and build (mockup)
> - F321: Plant and build (plan)
