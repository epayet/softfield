# F336: Projects set up before a step existed get a card for the steps they missed

The planning thread behind F336's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 19:20

> When a project is set up before a set-up step existed (like `[shots]` here, ADR 40), have the runner list the missing steps on the desk instead of waiting for a review to notice. From M19's review. Or maybe part of doctor, or is that too early?

## The lead, 2026-12-02 00:34

> I've drafted a plan for F336 on its branch: two lead tickets (both pass pre-flight) and a Decisions section in the card's doc. Nothing is queued until you approve it.
>
> 1. **Doctor or the runner: both, using the same list**: Putting it in doctor isn't too early: a new project meets each set-up step there. But doctor has two gaps today. It doesn't check `[shots]` or `[run]` at all, so even a new project could skip pictures and nobody would notice. And it only runs while a project is being set up, never again once the project is in the factory. That second gap is how Stampu reached M19 with no `[shots]`, and it took the whole of M19 ("Pictures for reviews: set up screenshots of Stampu's pages") to add them. So there will be one list of the steps that came later. Doctor shows them, and the runner checks the same list on the projects already in the factory.
>    Action: Ticket f336-01: doctor names the missing steps but never holds a project back for them, just as it does with the phone check.
> 2. **A card, not just a list on the desk**: I'd push back on a plain list. Filling in `[shots]` takes a Claude session in that project's folder, so a list on the desk would leave you holding a job you can't do from the dashboard. Instead, the runner plants one card on that project's board, for example "Set up what the factory added since: pictures for reviews", with the steps' own instructions as notes. It also asks the lead to plan it right away, so what reaches your desk is a plan ready to approve, and the runner then builds it. It's the same path M19 took, minus the review having to spot the gap first.
>    Action: Ticket f336-02, using the existing card writing from planting and the first-card planning request.
> 3. **Each step is offered once per project**: A project with no pages, like a command-line tool, would otherwise get the card again at every session. So the runner records each offer in the existing `once_steps` table: no new table and no new setting. If the project has no pages, the lead says so on the card's thread and you remove the card. It won't come back. A step added to the list later gets a card of its own.
>    Action: Decision D3 on the card.
> 4. **Which projects will get a card**: From here I can't read the other projects' folders, so I can't tell you yet which ones lack `[shots]` or `[run]`. Stampu has both now, thanks to M19. Coucou, coaster-ranker and wardrobe-teller each get checked at their next runner session, and only those missing a step get a card. Archived and forgotten projects are skipped.
>    Action: None: the first sessions after the tickets merge will show it.
> 5. **No mock-up**: Nothing new appears on a page. The card shows on the project's board and its plan on the desk, both exactly as they do for any planted card. Doctor's new lines only show in the terminal. Ask if you want a picture anyway.
>    Action: None
> 6. **Who builds it**: Both tickets are for the lead, because `runner/` is protected and developers can't change it. Each is small, about one step for the lead. The second waits for the first.
>    Action: Approve the plan to queue them.
>
> Proposals:
> - F336: projects set up before a step existed get a card for the steps they missed (plan)
