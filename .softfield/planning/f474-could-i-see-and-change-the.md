# F474: A Settings page: see the config, and change the everyday settings from the web

The planning thread behind F474's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-28 10:19

> Could I see and change the config from the web too?

## The lead, 2026-12-28 16:12

> Yes: I've drafted a Settings page with three tickets and a mock-up. The ticket check passes for all three; I couldn't open the mock-up in a browser here.
>
> 1. **Yes, you can see all of it**: A new Settings page, last in the menu, shows this computer's settings in plain words and the picked project's settings file with its comments. Today only `softfield config` in a terminal shows them.
>    Action: Three tickets: the safe save, the page, then changing settings on it.
> 2. **I'd let the page change only some of it**: The dashboard has no login, so anyone on your Wi-Fi can use it. The settings files also hold commands the runner runs, folders it writes to and your private notification address. For that reason we ruled a settings page out in F204, Publish Softfield to PyPI with CI. A fixed list of harmless settings avoids the problem: who does each kind of job, how much of Claude is kept back, how hard Claude thinks, and Claude Code's daily update. Someone on your Wi-Fi could still use up Claude's allowance that way, but they can already approve plans today.
>    Action: The plan's one choice is how much the page may change.
> 3. **The mock-up's values may not be yours**: I'm not allowed to read your live settings file, because it holds the notification address. The values come from its copy in the repo, plus what later decisions changed about who does what. I also haven't seen the mock-up in a browser.
>    Action: Look at the layout and the wording, not the numbers. The real page reads your live file.
>
> Proposals:
> - A Settings page that shows the config and changes the everyday settings (plan)
> - The Settings page, today and proposed (mockup)

## The owner, 2026-12-29 02:23

> Writes the code first and then. Then is nobody, in which scenario would the nobody then take over? Unclear. Same for Reads the latest work in the middle of a milestone. -- "Kept back from the week
> for planning, reviews and rescues" what is kept back here? -- How hard Opus thinks: use more common term like thinking effort it needs to be familiar to Claude terminology. I don't believe in shown only, make able to change everything. Is 'this project' the actual config file that the above is changing?

## The lead, 2026-12-29 02:44

> Every setting can now change from the page, and the plan has five tickets. The ticket check stops only on the new ADR, which waits for your yes. I couldn't open the mock-up in a browser here.
>
> 1. **What "nobody" means**: It means no second agent is listed, and what happens then depends on the job. For writing code: Qwen tries twice, then the ticket goes to whoever "takes a ticket that failed twice", Sonnet today. For the check in the middle of a milestone: the first agent also reads code it wrote itself. "First" and "Then" were the wrong words for some jobs, so each second list now says when it is used, for example "When the first wrote the code". A line under it says what happens with nobody.
>    Action: In the mock-up, set a second list to "nobody" and the line under it changes.
> 2. **What is kept back: nothing**: The words were out of date, in the mock-up and in `softfield config`. Since you decided the line should never idle, the 30% is only a mark. Once 70% of the week is used, lead tickets go last, after planning, reviews, rescues and developer tickets. Only 100% stops Claude. It also sets the week's pace. The 5-hour mark works the same way, at 75%.
>    Action: The page says "Lead tickets go last once the week is this much used: 70%", and `softfield config` gets the same words.
> 3. **It now says "Thinking effort"**: The choices are Claude Code's own, as in its `/effort` command: auto, low, medium, high, xhigh and max. Auto is Claude Code's own choice ([Claude Code's docs](https://code.claude.com/docs/en/model-config)).
>    Action: The page, `softfield config` and setup's question all use these words.
> 4. **Everything can change now**: "Shown only" is gone. The usual settings are lists and boxes. Everything else, such as the agents and their ratings, timeouts and test commands, changes through "Edit the whole file", like on the Memory page. If a file wouldn't load, the old one comes back and the page says why.
>    Action: Two more tickets: saving a file whole, and its editor on the page.
> 5. **I'd keep the risky ones to this computer**: The settings files hold commands the runner runs, and the dashboard has no login. If everything could change from any device, a guest's phone or a hacked camera on your Wi-Fi could make this computer run anything. People on your Wi-Fi can already approve a plan, but that goes through an agent and its checks and leaves a thread. So folders, addresses and whole files would change only in a browser on this computer. Who does what, the marks and the thinking effort would change from your phone too.
>    Action: Your choice, in the ADR.
> 6. **"This project" is a different file**: No, it isn't the file the settings above change. They change this computer's file, `~/.config/softfield/factory.toml`, which is for every project. "This project" is `.softfield/project.toml` in the picked project's folder: its test commands, limits and timeouts. Where both set the same thing, the project's file wins.
>    Action: Each part now has a heading with its file and what it is for, and both files can be edited.
>
> Proposals:
> - ADR 69: The Settings page can change every setting (adr)
> - The Settings page, every setting editable (mockup)
> - A Settings page where every setting can change (plan)

## The owner, 2026-12-29 02:50

> Claude too, when it has room
> nobody
> Nobody else: the local model tries a ticket twice, then "Takes a ticket that failed twice" below takes -- why the Claude too when it has room headline that's confusing there and it's not a setting. I still don't understand in what scenario the second model takes over? -- Lead tickets go last once the week is this much used
> Planning, reviews, rescues and developer tickets then go before them. Nothing is held back: only 100% stops Claude. It also sets the week's pace. -- still unclear to me. Otherwise fine for a first version

## The lead, 2026-12-29 02:53

> Each setting on the page is now one question with one list, and I corrected what I told you about the 70%. I couldn't open the mock-up in a browser here.
>
> 1. **"Claude too, when it has room" is gone**: It was a second list, but it looked like a headline. The page doesn't need it, because Claude already does this by itself. When Claude is at least 15 points under its pace for the week, the agent that "takes a ticket that failed twice" (Sonnet in the mock-up) writes the code from the first try. You asked for that rule in F437, about Claude taking developer tickets when its week has room.
>    Action: "Writes the code of a ticket" has one list. The line under it says when the other agent steps in.
> 2. **When a second agent takes over**: There are four cases. 1) The local model fails a ticket twice: Sonnet takes the third try. 2) A lead ticket is harder than difficulty 4, or Sonnet failed it: Opus does it. 3) Sonnet wrote some of the work being checked in the middle of a milestone: Opus checks it, so Sonnet doesn't check itself. 4) That check is due and Claude's allowance has run out: Copilot does it.
>    Action: Each case is now its own row that says when it applies, such as "Does that check when the agent above wrote some of the work". No row has two lists. I also dropped "If Claude is out and nothing else can run", because the local model already steps in then.
> 3. **What the 70% does: I explained it wrongly**: I said lead tickets go last once 70% of the week is used. In fact the 70% is spread over the seven days, about 10% a day. Three days after the reset, Claude is on pace up to 40%. If it has used 50% by then, the local model's tickets go before lead tickets until the days catch up. If nothing else can run, Claude goes on. A higher number means Claude does more and may run out before the reset.
>    Action: The row is now "Share of Claude's week to spread over its seven days". The line under it has this example, and its numbers follow the list. `softfield config` gets the same words.
> 4. **The 5-hour share is simpler**: It isn't spread out. Past 75% of the 5 hours, the local model's tickets go before lead tickets until the 5 hours reset. That leaves some of Claude for your own use.
>    Action: It has its own row and its own line, instead of "The same for the 5-hour allowance".
> 5. **One setting left the lists**: "Claude may write code while the 5-hour allowance is under 50%" only matters when Claude is listed second for writing code, and the page no longer offers that.
>    Action: It can still be changed through "Edit the whole file". The plan keeps its five tickets, and three of them have the new wording.
>
> Proposals:
> - The Settings page can change every setting (adr)
> - The Settings page, one question per row (mockup)
> - A Settings page, in five tickets (plan)

## The owner, 2026-12-29 10:29

> I approve your proposal “A Settings page, in five tickets” (f474-plan) with these changes.
>
> It's fine you can show the notification address too I'll need it to copy anyway. Don't mind the adr

## The lead, 2027-01-02 01:32

> The Settings page now shows the notification address, and the plan, tickets and mock-up all say so. The ticket check passes; I couldn't open the changed mock-up in a browser here.
>
> 1. **The notification address is shown, to copy**: It appears whole in its row and in the file's text, and on your phone too, since that's where you need it. A line beside it says the ntfy app asks only for the part after `ntfy.sh/`. Changing it still works only on this computer.
>    Action: The plan, the five tickets and the mock-up are changed. The address in the mock-up is made up.
> 2. **No new ADR**: The ADR you accepted for this page said the address is never shown. I added a dated line under that rule saying you changed it, as we did when you changed the notifications for Plant and build. Its status is untouched.
>    Action: Nothing to accept.
> 3. **What showing it costs**: Anyone on your Wi-Fi can now read the address. With it they could read your notifications from anywhere, and send you false ones. The notifications only name the project and the kind of thing that needs you, never a card's title.
>    Action: If it ever leaks, `docs/notifications-on-the-phone.md` has the steps to change it, under "If the topic leaks".
> 4. **I still keep it away from the agents' page reads and the Dropbox copies**: Agents can read dashboard pages as text, and what they write is kept in threads and in the repo. They will see "(hidden)" in its place. A saved change also loses the address from its record once it is applied or refused, because the database is copied to Dropbox. Two places still hold it: a change waiting for the runner's next pick, and the review's pictures of this page, which stay on this computer.
>    Action: Part of the same five tickets.
> 5. **These tickets are longer than your new four-line rule**: You accepted the rule of at most four things per ticket today, after these were written. I kept the five you approved. Four of them are the lead's, where length has mattered little. The third, changing settings on the page, goes to the local model and has ten lines; tickets that long passed about one time in three. If it fails twice, Sonnet takes it.
>    Action: To have the third one split before it runs, say so on this thread.
>
> Proposals:
> - A Settings page, in five tickets (plan)
> - The Settings page, today and proposed (mockup)
