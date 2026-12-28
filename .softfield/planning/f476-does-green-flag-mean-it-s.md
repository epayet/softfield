# F476: The pace flag is green only when well under the pace, yellow at normal pace

The planning thread behind F476's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-28 18:11

> does green flag mean it's under pace or normal pace? it's a bit confusing. i expect green flag to appear when under pace. when normal pace, show the yellow flag to show where it will become over pace and where the pace boundary is

## The lead, 2026-12-28 18:15

> Your reading is the better one, so I drafted it: a mock-up and one developer ticket.
>
> 1. **What green means today**: Today green means only "not over the pace", even by 1 point, so under pace and normal pace look the same. Right now Claude's week is at 3% with its pace at 11%: that is normal pace, yet its flag is green. I chose that rule in F437, Claude takes developer tickets while its week has room to spare, and it was too loose.
>    Action: Change it as you describe, in one ticket.
> 2. **Three states you can tell apart**: Well under pace: green stripes up to a green flag. Normal pace: a yellow flag where over pace starts, and no stripes. Over pace: the yellow flag with yellow stripes past it, as today. The mock-up shows all three with real readings; I couldn't open it in a browser from here.
>    Action: Look at the mock-up, Today against Proposed.
> 3. **Green starts at 15 points under the pace**: You didn't say how far under counts, so I took the distance "Room to spare" already uses. In 21 readings from last week, about 10 hours apart, 12 had a green flag. With this rule 4 stay green and 8 turn yellow.
>    Action: Use 15 points, the same number the runner uses, with no new setting. Tell me if you want green to start sooner.
>
> Proposals:
> - Three flags: under, normal and over pace (mockup)
> - Green flag only when well under the pace (plan)

## The owner, 2026-12-28 22:11

> I approve your proposal “Green flag only when well under the pace” (plan-f476) with these changes.
>
> Looks good I think. Don't clash with the ticket that reduces noise, don't add noise

## The lead, 2026-12-28 22:16

> The plan, its ticket and the mock-up now say that nothing is added to the page, and the ticket runs after the noise work on the same bar.
>
> 1. **It fits the noise plan**: F440, Say it once on every page, already took today's pace out of the words while Claude is under it: the bar shows it. This change keeps that. It only changes the flag's colour, and takes the green stripes away at normal pace, so the bar gets quieter. The ticket now forbids any new line, plate or hover text, and a test checks it at normal pace.
>    Action: Written into the ticket, the card and the mock-up.
> 2. **It waits for two tickets on the same bar**: One is F440's last ticket on the pace, which strengthens its tests. The other is from F472, on the "Last hours" plate, which edits the same template. This ticket now starts after both, so none of them undoes another.
>    Action: Both are set as tickets to wait for.
> 3. **The explanations don't get longer**: Two lines in "How to read the allowance" are reworded in place, with fewer words in total than today. My first wording of the History's key was longer than today's, so I cut it to: "pace that day, its flag green 15 points or more under it". The mock-up now shows that key too, Today against Proposed. I couldn't open the mock-up in a browser from here.
>    Action: Changed in the ticket and the mock-up.
>
> Proposals:
> - Green flag only when well under the pace (plan)
> - Which flag means what, Today and Proposed (mockup)
