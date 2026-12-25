# F437: Claude takes developer tickets while its week has room to spare

The planning thread behind F437's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:23

> I think we already have logic in place to use the allowance more towards the end of the week or less depending on pacing. I want to maximise my allowance usage if I have a lot left. Things like using sonnet instead of local dev for dev tickets or prioritising lead tickets rather than dev tickets in sole kind of under pace logic? Or maybe just towards the end in rush mode?

## The lead, 2026-12-25 09:41

> Today's logic only slows Claude down when it's ahead of its pace; nothing speeds it up when it's behind. I drafted a rule for that (ADR 66), two tickets and a mock-up.
>
> 1. **Your idea fits this week: 11% used, 47% expected by now**: Claude's week meter fell from 72% to 0% last night, with the same reset on Monday at 16:00 UTC. I can't tell why from our data. This is unusual: the twelve weeks before it each reached at least 99% before the reset, most of them two to four days early. So the rule is for the odd slow week, and an ordinary week should look the same as now.
>    Action: Nothing to do.
> 2. **Yes to Sonnet instead of the local model, while there is room**: When Claude's week is 15 points or more under today's pace, Sonnet takes a developer ticket's first two attempts. Closer than that, Qwen takes them again, by itself. The main gain is time: one job runs at a time, and Qwen holds the line about 39 minutes per ticket, while a Sonnet attempt takes about 4. The 42 developer tickets ready now would use only about 5 points of the week. The time saved goes to lead work, which uses the rest.
>    Action: ADR 66, built by f437-01 (lead).
> 3. **No to putting lead tickets first**: It would be a second order beside your board's, which you asked to be the only one. It also adds little: once Sonnet takes developer tickets, both kinds use Claude, so the order no longer changes how much gets used.
>    Action: The board's order stays as it is, with or without room.
> 4. **A rush only at the end would be too late**: The 5-hour window is the bottleneck. One full window is about 8 points of the week, and the last 17 hours hold three or four of them, so about 27 points at most. A week with 50 points left would still lose about half. The rule therefore starts as soon as the week falls behind. It also covers the last hours: there, Sonnet goes on while 15 points or more are left.
>    Action: Part of ADR 66.
> 5. **What it costs**: Opus checks Sonnet's code, at about $0.95 a checkpoint, where Sonnet checks Qwen's at $0.24. The graphics card rests while Sonnet develops, and Qwen's rating gets fewer results. When the 5-hour window passes its 75% mark, Qwen takes developer tickets until it resets, unless you have that window's "keep board order" lever on.
>    Action: Accepted as part of ADR 66, unless you object.
> 6. **The pages say when it's on**: A "Room to spare" plate shows under Claude's week on the Overview and the Planning page, with how far under the pace it is. The Queue's sentence says it too. There is no new lever or setting. I haven't opened the mock-up in a browser.
>    Action: Built by f437-02 (developer), from the mock-up.
> 7. **To help before Monday, it needs the fast lane**: At its normal place, this card waits behind 159 ready tickets and would miss this week's reset. In the fast lane, f437-01 could run today and leave about three days to use the room. I can't promise the week reaches 100%: that also depends on how much ready work can run.
>    Action: I recommend approving it into the fast lane.
> 8. **An old ticket goes**: f4-13 (Sonnet steps up after a failed attempt) was set aside in October and never built. This rule replaces it.
>    Action: f437-01 deletes it.
>
> Proposals:
> - ADR 66: Claude takes developer tickets while its week has room to spare (adr)
> - Room to spare, on the Overview and the Planning page (mockup)
> - F437: two tickets (plan)

## The lead, 2026-12-25 09:48

> Approved by the owner on 2026-12-25: approved plan/f437: queued f437-01-claude-takes-developer-tickets-with-room, f437-02-room-to-spare-plate; F437 goes last on the board

## The owner, 2026-12-25 10:23

> When I'm over pace there is a yellow over line that shows how much I'm over paced. Could we get a same green under pace to show until where were under pace? I want to see green flag too like the yellow flag

## The lead, 2026-12-25 10:30

> I added one ticket and a second mock-up for this. The two tickets you already approved don't change.
>
> 1. **Yes: green stripes up to a green flag**: When a meter is under its pace, thin green stripes run from what is used up to today's pace, and the post and flag there turn green. What is used stays solid green, so the two don't look alike. With the 10:22 readings, Claude's week would be solid to 14% and striped to 48%. Over the pace, the yellow stays exactly as it is.
>    Action: Built by f437-03 (developer), after the "Room to spare" plate.
> 2. **Why you see no flag at all right now**: Claude's week draws no pace while its "keep board order" lever is on, and yours is on until 13:11. With the lever off, a flag does show under the pace, but it is yellow too. The green will show with the lever on as well, since the room is there either way. The yellow stays hidden with the lever on, because being over pace then changes nothing.
>    Action: Part of f437-03.
> 3. **It shows at any distance under the pace**: The "Room to spare" plate appears only from 15 points under, when Claude starts taking developer tickets. The green stripes show from the first point under, as the yellow ones do over. So stripes without the plate mean you are under pace, but not by enough to change who works.
>    Action: Part of f437-03.
> 4. **Copilot and the History get it too**: The same drawing makes every meter, so Copilot's month and the History's "When it was picked" meters turn green under their pace as well. The words "on pace" become "under pace", because "on pace" would read oddly beside "34 points under today's pace".
>    Action: Part of f437-03.
> 5. **The mock-up**: It shows the Overview, the Planning page and the History with the 10:22 readings, plus an over-pace example that stays the same. I haven't opened it in a browser.
>    Action: Look at the green stripes on your phone, and tell me if they are too faint or too strong.
>
> Proposals:
> - Under pace, in green (mockup)
> - F437: one more ticket, green up to the pace (replan)
