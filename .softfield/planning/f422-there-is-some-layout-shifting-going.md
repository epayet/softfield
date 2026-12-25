# F422: Run and Stop on the Projects page no longer make the page jump

The planning thread behind F422's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 09:43

> There is some layout shifting going on on the projects page when doing docker stuff rum button etc

## The lead, 2026-12-24 12:11

> You're right, the app's row does change size, and I found four causes in the code. The plan is two tickets and a mock-up that steps through a Run and a Stop.
>
> 1. **Why it jumps**: Every step of a Run or a Stop changes the size of the app's row. Pressing adds a "starting…" line. Building removes Run and adds one or two lines. Running brings three buttons, which take two lines on a phone. The Logs box that Run opens also grows as its lines arrive. I read this in the code and haven't measured it in a browser: the first ticket measures it before changing anything.
>    Action: Fixed by the two tickets below.
> 2. **Logs also blinks while an app builds**: The row refreshes itself every 5 seconds while it is busy. Each time, it hides its Logs button until the answer comes, as if you had pressed something.
>    Action: Fixed in f422-01.
> 3. **The row keeps one height**: Run (or Open), Stop and Logs get three fixed places. A button you can't press is switched off instead of removed. What the app is doing always sits on one line, which stays there when empty and is cut with "…" when it's too long. Only a crash, a failed update or a failed press adds lines, because it has something new to tell you.
>    Action: f422-01, done by the lead: at this difficulty the local model's first try passes 16% of the time.
> 4. **The cost: taller rows on a phone**: On a phone, a stopped app's row becomes about one button line taller than today, because it keeps the room a running app needs. On a desktop everything fits on one line. I think a page that stays still is worth it.
>    Action: Compare both at phone width in the mock-up.
> 5. **Run still opens the Logs box**: That moves the page once, by the height of the box. I kept it because you asked for it in F352, Pressing Run on the Projects page opens the app's Logs box by itself. The box is now 12 lines tall from the start, so nothing moves after that.
>    Action: f422-02, for a developer.
> 6. **Seen nearby: Forget stays off after Stop**: In the Archived bay, stopping an app leaves "Its app is running: stop it first, then Forget" and the switched-off Forget button until you reload the page. It's a separate problem, so it isn't in this plan.
>    Action: Text to plant if you want it fixed: "In the Archived bay on the Projects page, Forget should switch on by itself once the app has stopped, without a reload."
> 7. **The mock-up hasn't been opened in a browser**: I can't open one from here. It shows each plate's height in pixels, measured on your screen, so you can check the jump yourself.
>    Action: Tell me here if something in it looks wrong.
>
> Proposals:
> - An app row that keeps its height (mockup)
> - Run and Stop no longer make the Projects page jump (plan)

## The owner, 2026-12-25 08:48

> The mock up row also grows will that be in real code afterwards too?

## The lead, 2026-12-25 08:52

> Yes, the real page will also grow, once, when Run opens the Logs box. I've added a switch to the mock-up so you can compare it with a Run that moves nothing.
>
> 1. **Will the real page grow too?**: Yes, once. In Proposed, the app's row is meant to keep one height from Stopped to Running and back. What grows when you press Run is the Logs box opening under it, by about 260 px going by its styles. The real page will do the same, then stay still until you close the box. A crash also adds lines, for its reason and its fix button.
>    Action: Nothing to do: this is how the plan stands.
> 2. **Should Run still open the Logs box?**: I recommend no: then pressing Run moves nothing at all. You asked for the box in F352, Pressing Run on the Projects page opens the app's Logs box by itself, to see the build start without another tap. The new status line now shows that in the row: what it is doing, for how long, and the build's last line. The cost is one tap on Logs when you want more than that line.
>    Action: Choose: (a) Run leaves Logs closed (recommended), and I add a small ticket for it; (b) Run opens Logs, as the plan says now.
> 3. **The mock-up lets you compare both**: The number beside each title mixed the row and the Logs box together, so it looked as if the row grew. It now gives the two heights apart. A new switch, "Run opens Logs" or "Run leaves Logs closed", shows both choices. I haven't opened it in a browser.
>    Action: Step from 1 Stopped to 4 Running with each choice. If the "app row" number changes between those steps in Proposed, tell me: that would be a mistake.
> 4. **One more jump found and covered**: Just after the build, while the app's container is still getting ready, today's row adds a line such as "Up 3 seconds (health: starting)". The ticket didn't mention it. Those words now go in the same status line, so the row keeps its height there too.
>    Action: Added to f422-01's checks.
>
> Proposals:
> - Run and Stop on the Projects page no longer make the page jump (plan)
> - An app row that keeps its height (mockup)

## The owner, 2026-12-25 09:28

> What I mean is that the mock up has the bug too it overflows as well?

## The lead, 2026-12-25 09:44

> You're right, and I missed it: the row overflows sideways in the mock-up, and today's page has the same fault. I've corrected the mock-up and added the fix to the first ticket.
>
> 1. **Does the mock-up overflow too?**: Yes. While an app builds, its row shows the build's last line, such as "#7 [web 4/5] RUN pip install…". That line should be cut with "…", but instead it stretches the row past the edge of its plate. The real page does this today. I had copied the fault into Proposed as well, so building it as drawn would have kept the bug.
>    Action: Proposed is corrected: the long line is now cut at the row's edge. Today still overflows on purpose, because that is the live page.
> 2. **The real page gets the same fix**: The plan only covered the row's height, not its width. The first ticket now also keeps the row inside its plate on a phone, in the project list and in the Archived bay. Its test uses a long build line, because today's phone test of this page has no app building and so never saw the problem.
>    Action: Added to f422-01, with its own check.
> 3. **How to check it**: I found this by reading the styles, and I can't open the mock-up in a browser from here. The title of each version now also says "sticks out N px" when the row passes its plate.
>    Action: At phone width, choose 3 Building: Today should say it sticks out, and Proposed should not. If Proposed still overflows, tell me at which step.
> 4. **Should Run still open the Logs box?**: I need to correct my last answer. I said the row would show the build's last line, so you could do without the box. On a phone the line has room for about 30 characters once it is cut: you see "Building the image · 40 s", but not the build's own line. On a desktop you see both. I still recommend leaving the box closed, because then Run moves nothing, but on a phone you would tap Logs to follow the build.
>    Action: Choose: (a) Run leaves Logs closed (recommended), and I add a small ticket for it; (b) Run opens Logs, as the plan says now.
>
> Proposals:
> - Run and Stop on the Projects page no longer make the page jump (plan)
> - An app row that keeps its height (mockup)
