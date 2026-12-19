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

## The lead, 2026-12-10 23:27

> Approved by the owner on 2026-12-10: approved plan/f380: queued f380-01-lane-plant-goes-first, f380-02-plant-box-one-send; F380 goes last on the board

## The owner, 2026-12-17 09:42

> I haven't tested all the options yet, seems to work. I think the buttons to plant suggestions from reviews and other places would benefit some similar treatment. currenly it's 'lpant and ask the lead', 'plant and build', plant' and 'edit first'. that's fine, it's just missing the plant and build on the fast lane which i'm mainly interested about. could simply add a new button, or something smarter

## The lead, 2026-12-17 14:00

> I've drafted a third ticket that adds the Plant box's Fast lane switch to every review idea plate, with a mock-up showing two ways to do it. Nothing changes in the runner: it already takes the fast lane on any plant. Pre-flight passes for the new ticket, f380-03.
>
> 1. **A Fast lane switch on each idea plate (recommended)**: Each idea plate gets the same Fast lane switch as the Plant box, off on every plate. With it off, nothing changes: the same four buttons, one tap. With it on, Plant and ask the lead becomes "Ask · fast lane" and Plant and build becomes "Build · fast lane", both in the lane's black-and-yellow stripe. Plant is switched off, as Just plant is in the box, and Edit first stays. A fast build takes two taps: the switch, then Build · fast lane. Reviews, a card's sign-off page and the weekly reports all draw ideas from one shared template, so one change covers all three.
>    Action: Ticket f380-03, lane on idea plates (developer). Picture: Proposed A in the mock-up
> 2. **Why not simply a fifth button**: A "Build · fast lane" button (B in the mock-up) saves one tap. But on a phone five buttons wrap to about four rows, on every idea of every review, and there would be no Ask in the fast lane unless we add a sixth button. The switch also works the way you liked in the Plant box: you pick the lane, and the buttons tell you what they'll do. I recommend A. Choices: A (switch) or B (fifth button).
>    Action: Your answer decides f380-03's picture
> 3. **Nothing new in the runner**: The runner already takes the fast lane on any plant, whichever page sent it (ADR 62, accepted 10 Dec). The ticket's only code change is in the plate's script: with the switch on, it adds the fast lane to what the button sends. An idea planted in the fast lane gets the same treatment as one from the Plant box: its thread is starred so the lead answers it next. Planted to build, it goes first on the board; planted to ask, its plan waits for your Approve first.
>    Action: In D8 on the card
> 4. **The fix buttons on Projects stay as they are**: The other plant buttons are "Plant and ask the lead to fix it" (a broken app) and "…for a stack" on the Projects page. Each is a single ask with no build option, and you didn't ask for the lane there, so this card leaves them alone. If you ever want a broken app fixed first, they're a later card.
>    Action: Listed under Later on the card
> 5. **It runs after the rest of F380's work and before the review**: f380-01 and f380-02 are merged, so f380-03 can run as soon as you approve. F380 is second on the board, so it should be picked within an hour or so. It's a developer ticket, simpler than f380-02 (that one took 3 attempts): one switch, one script change, no server change. The plate's "On its way" line will also say fast lane, so you can see the choice was taken.
>    Action: Nothing
>
> Proposals:
> - F380: the fast lane on a review's idea plates (plan)
> - F380 mock-up: a review's idea plate, with the fast lane (mockup)
