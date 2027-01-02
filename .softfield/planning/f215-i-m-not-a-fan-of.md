# F215: A plain floor: the grid comes off the dashboard's background

The planning thread behind F215's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-04 07:52

> I'm not a fan of the grid like background

## The lead, 2026-11-04 07:56

> Planning removes the grid and draws a plain floor to compare with today's; only the first question below needs your answer.
>
> 1. **The grid comes off every page**: The lines are one background on the page itself, every 32 px, added with F81, Bring the factory theme to the older pages. Taking it off clears every page, in both themes, with one small change. I agree with you: the panels already carry the theme with their plates, corner ticks and hazard stripes, and the lines only added noise in the gaps between them.
>    Action: A developer ticket removes it and turns the test that kept the grid in place into one that keeps it out. The mock-up shows the Overview before and after, night and light.
> 2. **A flat floor, or a soft light from above?**: A flat floor is my recommendation: it is simplest, and it is what you asked for. Your theme rule says to offer something bolder, so the mock-up's Lit button shows the other choice: no lines, with a soft glow at the top that fades into the floor. It needs one new colour, and most of it sits behind the panels, so it adds little.
>    Action: Press Lit in the mock-up (on a wide screen all three sit side by side). Say nothing and it stays flat; if you choose Lit, I change the ticket.
> 3. **Your theme rule names the grid, so it changes too**: The Factory theme preference lists "a faint grid" as part of the look. If it stays, the next mock-up or page would bring the grid back. This changes what you set in F88, Add to lead memory that new factory work is themed, so it's flagged in the plan.
>    Action: A small lead ticket takes the grid out of the rule and out of F81's decisions, dated today with your reason.
> 4. **Other patterns stay**: Table rows and empty bars use a colour that happens to be called "grid", but they draw no grid and look the same after this. The diagonal hatch behind the board's plots and the faded striped crates are a different look, so I left them. If those bother you too, tell me here and I'll add them.
>    Action: Nothing, unless you name one.
> 5. **It runs last unless you move it**: F215 sits at the end of the board, so about 100 ready tickets would go first, which at about 22 minutes each is days of work. The work itself is about one ticket's worth.
>    Action: To see it soon, drag the card up the board after you approve; I'd put it near the top, since it is this small.
>
> Proposals:
> - A plain floor: the grid comes off (plan)
> - F215 mock-up: the floor without its grid (mockup)

## The lead, 2026-11-04 08:04

> Approved by the owner on 2026-11-04: approved plan/f215: queued f215-01-floor-without-grid, f215-02-theme-rule-without-grid

## The runner, 2027-01-02 07:03

> f215-02-theme-rule-without-grid blocked: the lead ticket changed nothing.
> It said: “I changed nothing: the ticket can't be done as written. It tells me to edit the "Factory theme" preference in runner/instructions/author/owner.md, but that rule now lives in .softfield/project.md (line 16, and "Ornament never looks like a status" on line 18). The author's file has no mention of a grid, and project.md is not among this ticket's files. This is already planned:…”
> It left no branch; its run's logs are in .softfield/var/runs/20270102-070244/f215-02-theme-rule-without-grid, the whole message in final-message.md there.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2027-01-02 07:05

> The grid is already off every page. The ticket that removes it from your theme rule stopped because it named a file the rule had since left. Approving the replan points it at the right one. Point 2 is a related rule you may want fixed sooner.
>
> 1. **The ticket looked for the rule in its old file**: It was written on 4 November, when the Factory theme rule was in the author's default preferences. F180 moved that rule into Softfield's own rules file on 9 December, so the ticket found nothing to change there and stopped. F443, Two waiting tickets write their rules in the file Softfield's jobs read, was planned to correct it, but it sits far lower on the board and this ticket ran first.
>    Action: The same ticket comes back pointed at Softfield's rules file, with the exact wording F443 had planned. It is still one small lead ticket.
> 2. **F443 is still needed, and sooner is better**: F37, Every number the lead writes says what it is, had the same problem but didn't stop. It put your rule about naming cards beside their numbers in the author's defaults. Your own preferences file replaces those on this machine, so your lead jobs don't read the rule there, and it would ship to other owners as a default. F443's one lead ticket moves it to the right file, and it works whether it runs before or after this one.
>    Action: Move F443 near the top of the board: it is one small ticket, and F37's rule stays in the wrong file until it runs.
>
> Proposals:
> - Bring back the theme rule ticket, pointed at the right file (replan)
