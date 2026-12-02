# F320: A floating Top button, in the factory look, on every long page

The planning thread behind F320's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-30 16:22

> a back to top button in the theme of the factory wolud be cool, the board is getting long to scroll. probably floating

## The lead, 2026-11-30 21:24

> I've drafted a mock-up, the card's plan and one developer ticket. The ticket passes the ticket check, and nothing is queued until you approve.
>
> 1. **Yes, floating, at the bottom right**: The board is long: 64 seeds and 83 planted cards. On a phone you only see one stage at a time, and the buttons that switch stage are at the top. Today, scrolling up brings the top bar back but leaves you deep in the list. A Top button shows once you're more than a screen down, and one press takes you back to the stage buttons, so changing stage from the bottom of Planted takes two taps.
>    Action: Ticket f320-01, built as the mock-up draws it.
> 2. **On every page, not only the board**: I'd put it in the shared page frame, so it costs the same as the board alone. Threads, milestone pages and Tickets get long too: F305's thread, Find what writes terabytes to the SSD, is a good example. It only shows on a page longer than about two screens, so short pages like Projects never show it.
>    Action: Decision D1. Say so if you want it on the board only.
> 3. **It never covers a button**: Three things already sit at the bottom of the screen: the board's 'Send new order' bar, the Send box on a thread on a phone, and the card sheet on the factory floor. The Top button rises above whichever one is showing. It is hidden on the floor's map, which doesn't scroll.
>    Action: Decision D4 and a test in the ticket.
> 4. **The look: a lift call button**: A dark plate with the cut corner, a hazard stripe down its left edge, a small corner mark, a yellow double chevron and the word 'Top'. It uses only colours the dashboard already has, and no colour that means a status. Following your rule to lean bolder, this is the version proposed. A calmer one, without the stripe and corner mark, is drawn next to it in the mock-up.
>    Action: Pick the calmer one if the stripe is too much.
> 5. **Not a stage row that stays pinned to the top**: Another option for the phone board would be keeping the stage buttons always visible at the top. I recommend against it: it would take a line above the fold on every page view, where what's running comes first. The Top button gets the same result without using space.
>    Action: Nothing for now. It would be a card of its own if the button isn't enough.
> 6. **A developer builds it**: It's a small change to two files that aren't protected, and there's an existing example to follow: the script that hides the phone's top bar as you scroll. Estimated difficulty 2, about one ticket's time (around 44 minutes lately).
>    Action: One developer ticket, f320-01.
>
> Proposals:
> - F320: a floating Top button on every long page (plan)
> - F320 mock-up: a floating Top button (mockup)

## The lead, 2026-12-01 04:29

> Approved by the owner on 2026-12-01: approved plan/f320: queued f320-01-back-to-top-plate; F320 goes last on the board

## The runner, 2026-12-02 03:32

> f320-02-top-plate-follows-the-bottom-bars blocked: the escalation answered nothing on task/f320-02-top-plate-follows-the-bottom-bars, not finish on task/f320-02-top-plate-follows-the-bottom-bars; its work is on task/f320-02-top-plate-follows-the-bottom-bars.
> Its work is on task/f320-02-top-plate-follows-the-bottom-bars; its run's logs are in .softfield/var/runs/20261202-001628.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-02 03:35

> f320-02's fix is finished and kept in commit `79614d42`. I've drafted a replan that turns f320-02 into a short lead ticket to land that commit.
>
> 1. **What went wrong: the decision went to the wrong folder**: The local model failed three times on a single test, not on the fix itself. To make the phone's Send box stick to the bottom of the screen, the test made the whole page taller, but the box only sticks within the conversation it sits in. The escalation corrected the test, put back a page file the model had moved, checked that the new tests fail without the fix, and saw every check pass. That escalation had paused at a Claude limit and picked up again in a new run. It then wrote its 'finish' decision in the new run's folder, while the runner reads it from the ticket's own folder. The runner found no decision and blocked the ticket. The same thing happened to f256-02 on 26 November.
>    Action: Nothing new for the cause: F331, Resumed Claude jobs write their files where their first prompt said, already fixes it and is third in the queue.
> 2. **The fix: land the finished work, don't rebuild it**: The branch holds the finished change against main: the Top button's script, three tests and a note for the developers. A developer can't carry it over: the gates refuse a developer's change to the developers' notes, which are protected. A lead ticket starts from main and resets the branch, so the ticket copies the files from commit 79614d42 by hand, as f256-02 did. That's difficulty 1: a short job plus the full test run. Building it again from scratch would pay for the work twice.
>    Action: Replan: f320-02 comes back as a lead ticket, under the same name.
> 3. **Pause first if you want to look at it before it runs**: The ticket depends on nothing, so the runner could take it soon after you approve. Approving the replan lifts any pause you've set.
>    Action: Pause from the top bar if you want to read the ticket before it runs; otherwise just approve.
>
> Proposals:
> - F320: land f320-02's finished fix instead of rebuilding it (replan)
