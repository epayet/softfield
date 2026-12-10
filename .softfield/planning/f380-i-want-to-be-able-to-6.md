# F380: Plant and build in the fast lane, from a Plant box that stays simple

The planning thread behind F380's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 00:15

> I want to be able to plant and build on fast lane so that it goes The fastest in. It's getting to be quite a few suboptions now, I wonder how to keep smooth ui

## The lead, 2026-12-10 02:28

> I've drafted a plan for planting straight into the fast lane, plus a mock-up of a Plant box that keeps one send button as more options join it. ADR 62 has to be accepted before the plan can be approved. Ticket pre-flight passes for f380-02; f380-01 is held only until ADR 62 is accepted. The other problems pre-flight listed are in other cards' tickets, not this one.
>
> 1. **What "the fastest" can and can't mean**: Today a planted-to-build card joins the board last (ADR 57, Plant and build, item 6), behind 204 ready tickets, about 40 hours at 12 minutes each. Then you have to open the card and pull its fast lane lever. A fast-lane plant would skip all of that: its reply is the next one the lead writes, its plan is approved as "Approve and go first", and its tickets are the next work taken. Two waits stay: the job already running finishes first (about 12 minutes typically), and the runner only takes the plant at its next pick.
>    Action: Nothing: this is what the plan delivers.
> 2. **This changes an accepted rule, so it needs an ADR**: ADR 57 item 6 says a plan approved on its own joins the line last. ADR 62 makes an exception only when you switch on the fast lane. Nothing else in ADR 57 changes: a plan that drafts an ADR, asks you something or is refused still waits for you.
>    Action: Accept ADR 62 before approving the plan. Pre-flight holds f380-01 until it's accepted.
> 3. **Hidden cost: the reserve, spent on a plan nobody read**: A fast-lane card may use Claude's reserve (ADR 35, A marked card goes first). Put together with build, that reserve goes on a plan you didn't read. ADR 57's checks still stop ADRs, questions and refused approvals, and the milestone review is the check on the rest. I think that's fine because you choose it per idea, but it's the one real risk here.
>    Action: Written in ADR 62's Consequences.
> 4. **Its reply goes first by starring the thread**: Planning replies wait for each other: 90 minutes on average on 1 Dec. Rather than add a second way to sort them, a fast-lane plant stars its own thread (F333, Star the planning threads you care about) when it's planted, so its reply moves to the front of the planning line. You'll see the star on the desk and can take it off. So this card waits for f333-01, which is 25th in the queue.
>    Action: f380-01 waits for f333-01.
> 5. **Smooth UI: choose, then one send button**: More buttons won't scale: three are already there, F268 (upload files) is about to add "Add a file", and a fast-lane button would make five. My recommendation (mock-up, Proposed A): a "Then" selector with Ask the lead / Build / Just plant, a row of on/off switches (Fast lane, which works only under Build, and later Add a file), and one send button whose words say what it will do. With the lane on, the button wears the lane's black-and-yellow stripe. The three-sentence hint becomes one line for the chosen way. The cost is one more tap for Build (tap Build, then send); Ask the lead, the most common, stays one tap after typing.
>    Action: Ticket f380-02, built from .softfield/cards/f380-mockup/plant-box.html.
> 6. **A or B?**: The mock-up also draws B, the calmer variant: today's three buttons plus a small "Fast" switch stuck to Plant and build. That's one tap less for a fast build, but every later option is another button, and on a phone the row already wraps to three lines. I recommend A. Choices: A (one selector, one send) or B (today's buttons plus a switch).
>    Action: Your answer decides f380-02's picture.
> 7. **Nothing carries over to the next plant**: After each plant the box goes back to Ask the lead with the fast lane off. Build and the lane both spend work you haven't read, so you shouldn't be able to leave them on by accident for the next idea.
>    Action: In D5 and f380-02's Done when.
> 8. **Coming shows how a plant was sent**: A plant waiting in Coming doesn't say today whether it was sent to build. It gets a small striped tag, "build" or "build · fast lane", so you can check the choice before the runner takes it (you can still edit or cancel it there).
>    Action: In f380-02.
> 9. **Review idea plates keep their buttons**: The Plant / Plant and build buttons on a review's idea plates stay as they are, to keep this card small. A fast lane there is listed under Later on the card.
>    Action: Later, on the card.
>
> Proposals:
> - ADR 62: Plant and build in the fast lane (adr)
> - The Plant box: choose, then one send (mockup)
> - F380: plant and build in the fast lane (plan)

## The owner, 2026-12-10 10:18

> i like A. i like that the underline is different between ask the lead and build. just plant is the same as ask, make it different, a bit calmer maybe or green or something. i'm also thinking it'd be good to be able to "ask the lead on fast lane" as well, is that the same as starring it from the other project? let's add something like that

## The lead, 2026-12-10 12:29

> I've updated the plan for both changes: Just plant now has its own, calmer look, and the fast lane switch also works under Ask the lead. The mock-up, ADR 62 and both tickets are revised. Pre-flight passes for f380-02. f380-01 is still held only until you accept ADR 62.
>
> 1. **Mock-up A, with three different underlines**: Each choice now has its own underline. Ask the lead keeps the yellow bar and Build the hazard stripe. Just plant gets a thin grey bar, and its send button is outlined instead of yellow, because nothing runs. I didn't use green: on every page green means "good" (a merge, a pass), so a green Plant would read as a status. I dropped variant B from the mock-up.
>    Action: In the mock-up, D5 and f380-02's Done when.
> 2. **Ask the lead in the fast lane: a star, plus a reminder at approval**: Partly the same as starring. A star (F333, Star the planning threads you care about) only moves the lead's reply ahead of other replies; it does nothing to the tickets. So Ask the lead with the fast lane does two things. It stars the thread when you plant, so the lead answers it next. Then, when the plan comes back, the desk item says "You planted it for the fast lane: Approve first puts it there." I kept plain Approve as it is (joins the line last) instead of making it go first for these plans. Otherwise the same button would mean two things depending on how the card was planted, and you'd have no easy way to say "actually, not first". The switch is off under Just plant, where nothing runs.
>    Action: ADR 62 item 4 rewritten, and "Settled with the owner" added to it and the card. f380-01 covers the asked case, f380-02 the switch and the "ask · fast lane" tag in Coming.
> 3. **Hidden cost: an asked lane plant doesn't use the reserve until you approve**: An asked plan only spends anything once you press Approve first, so the reserve risk in ADR 62 still applies only to built plants. Starring does cost the other threads waiting for a reply: each fast-lane plant moves ahead of them. If you plant many in the lane, that ordering stops meaning much.
>    Action: Nothing: this is the same trade-off as starring.
>
> Proposals:
> - ADR 62: Plant and build in the fast lane (adr)
> - The Plant box: choose, then one send (mockup)
> - F380: plant and build in the fast lane (plan)
