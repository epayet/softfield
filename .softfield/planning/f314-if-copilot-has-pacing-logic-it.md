# F314: Copilot's month meter shows its pace, like Claude's week

The planning thread behind F314's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-26 16:00

> if copilot has pacing logic, it should show on the overview page the same way the claude bars have pacing

## The lead, 2026-11-26 16:04

> I've drafted a plan for F314: a mock-up of Copilot's month meter with its pace drawn on it, the card's decisions, and two developer tickets (both pass the ticket check).
>
> 1. **Copilot already has a pace; the page doesn't show it**: Yes. The runner treats Copilot's 200-credit month as a paced window, with the same pace line as Claude's week. The line limits only one thing: Copilot reading a finished milestone while Claude is out (a pre-review, ADR 51). When Copilot stands in for a Claude checkpoint, it may use the whole month. The Overview shows none of this. Copilot's bar is just a fill, 13% today, because the page draws the pace post and the 'at this rate' line for Claude only (F61 D5).
>    Action: Plan F314: Copilot's month gets the post, the stripes past it, the hatched ghost and the 'at this rate' line, all from the runner's own pace functions, so the page can't disagree with what the runner does.
> 2. **What the meter will look like**: The mock-up shows today's real readings. Copilot's month is at 13% and on course for about 16% by the reset on 1 Dec. This late in the month the post has already reached 100%, because the pace line runs a few days ahead. So the mock-up also shows the same meter on 10 Nov (5% used, post at 46%) and an over-pace example that has never happened. The legend says what the post and the stripes mean for each agent.
>    Action: Look at Proposed in the mock-up: .softfield/cards/f314-mockup/copilot-pace.html.
> 3. **Over pace: one line for Copilot, not a plate**: Claude's 'Over pace' plate is there because it holds lead tickets back. Copilot over pace holds back nothing except its milestone readings, and a plate would undo the phone height F254 just won (three windows under 280 px). So Copilot gets the stripes plus one small line: 'Over pace: no milestone reading until about …; it still stands in for Claude's checkpoints'.
>    Action: D3 in the card. Tell me if you'd rather have the full plate.
> 4. **The real gap: Copilot's free month mostly goes unused**: At this rate, about 84% of this month's free Copilot credits will be lost at the reset. Once drawn, the post will show that every month, because Copilot only works when Claude is out. What would make the pace matter is F140, 'Copilot does the checkpoints first, within its monthly pace' (an idea since 15 Oct). It makes the pace line the rule for every checkpoint. One of the things it needed, dropping Claude's re-check after a stand-in, is done (ADR 53, from F282).
>    Action: Keep F314 small. I recommend moving F140 up the board when you want Copilot used more; I'll plan it on its own thread. It needs an ADR that changes ADR 16 item 9. F314's meter is what will show whether it's working.
> 5. **Two developer tickets, no lead work**: f314-01 works out Copilot's pace and its 'at this rate' line in the overview's Python, following claude_pace. f314-02 draws them and rewords the legend. The second ticket also removes the meter template's hard-coded 'Claude week only' test, so the Planning page's bars stay as they are. Neither touches runner/.
>    Action: Approve the plan. The tickets queue in board order.
>
> Proposals:
> - F314: Copilot's month meter shows its pace, like Claude's week (plan)
> - F314 mock-up: Copilot's month shows its pace (mockup)
