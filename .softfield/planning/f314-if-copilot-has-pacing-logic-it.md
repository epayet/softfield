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

## The lead, 2026-11-27 07:46

> Approved by the owner on 2026-11-27: approved plan/f314: queued f314-01-copilot-month-pace, f314-02-copilot-post-on-the-meter; F314 goes last on the board

## The owner, 2026-12-01 16:27

> it says there hasn't been any copilot reading on overview but i'm sure there's been some copilots calls, is it broken?

## The lead, 2026-12-01 17:49

> Yes, it's broken. Copilot ran six times today but none of those runs recorded a reading. I've added two tickets to F314, Copilot's month meter shows its pace, like Claude's week: one to find and fix why, one to make the meter say so.
>
> 1. **Yes, Copilot ran six times today and none of those runs recorded a reading**: Copilot did two checkpoints and four pre-reviews today (jobs 2998, 3041, 3044, 3045, 3050 and 3051), all passed. After each job the runner should ask GitHub how much of the month is used; today all six attempts came back empty. The last reading is from 26 Nov at 13:00 (13%), and Copilot didn't run between then and today. The month reset on 1 Dec, so the meter can only say 'reset since, no new reading', which looks as if Copilot did nothing.
>    Action: f314-04 and f314-05 below.
> 2. **Why: probably gh's login after Monday's restart, but I can't confirm it from here**: The code that reads Copilot's usage hasn't changed, and the code that stores readings works. So the GitHub call itself failed, and the runner drops the reason without a trace. The likeliest cause is that the computer restarted on 30 Nov at 16:11 and gh, run by the runner, can no longer read its login. The Copilot tool keeps its own login, which is why the jobs themselves still ran. The other possibility is that GitHub answers differently on the day of the reset. I can't run gh from this thread, so it's a guess until the ticket runs it.
>    Action: f314-04 (lead, because runner/ is protected) runs `gh auth status` and the usage call in the runner's own environment and writes the cause in the card. If the cause is in the code, it fixes it; if it's gh's login, it says what you need to do once. From then on, a failed read leaves a note in the run saying why.
> 3. **Side effect: Copilot has no limit while it's unread**: With no reading, the runner doesn't know Copilot's month, so all six jobs ran as 'capacity unknown, used until refused'. Neither the pace line nor the cap you just got on the meter applies until a reading comes back. It's a free tier, so the worst case is Copilot running out early this month.
>    Action: Nothing extra: f314-04 brings the readings back.
> 4. **The meter says when Copilot ran but wasn't read**: When Copilot jobs ended after the last reading, the meter will read 'Copilot ran N times since, but its usage couldn't be read', instead of the misleading 'no new reading'. It's a change of words only, so I haven't drawn a mock-up.
>    Action: f314-05 (developer), which doesn't wait for f314-04.
>
> Proposals:
> - F314: Copilot's month is read again, and says why when it isn't (plan)

## The owner, 2026-12-01 19:31

> there was an issue with my gh command, sholud be back now. replan accordingly

## The lead, 2026-12-02 03:20

> Copilot's readings came back once you fixed gh, so the plan is now smaller: no more digging into the cause, only making a future failure visible. Both tickets pass the ticket check.
>
> 1. **Copilot's readings are back**: Readings came back after three pre-reviews on 1 Dec at 21:34: Copilot's month is at 9% and resets on 1 Jan. The checkpoint at 18:03 was the last job with no reading. So the meter, its pace post and the runner's limit on Copilot all work again.
>    Action: I wrote the cause, your gh command, into the card, so there's nothing left to diagnose.
> 2. **f314-04 now only makes a failed read say why**: The ticket no longer runs gh to look for the cause. If a read fails, the run's notes say 'Copilot's month wasn't read: <why>', such as gh's error or a missing field. A broken gh login cost a day of Copilot running with no limit, and nothing showed why. With this note, the next time takes a glance, not a thread.
>    Action: f314-04 (lead, small, because runner/ is protected).
> 3. **I'm keeping f314-05: the meter's words**: This is what would have shown you the problem on the Overview: 'Copilot ran N times since, but its usage couldn't be read' instead of 'reset since, no new reading'. It's a change of words only, so there's no mock-up. If you think the run's note alone is enough, say so and I'll drop it.
>    Action: f314-05 (developer), unchanged.
>
> Proposals:
> - F314: a failed read of Copilot's month shows, in the run and on the meter (plan)
