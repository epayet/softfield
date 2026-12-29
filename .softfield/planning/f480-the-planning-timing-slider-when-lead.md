# F480: Planning: no guessed times, and the lead's replies are always read

The planning thread behind F480's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-29 02:28

> The planning timing slider when lead is replying is fake, remove it. Use the same highlighting style of what's being worked on as the planning and the queue

## The owner, 2026-12-29 02:44

> Generally any time estimate in this page is just noisr

## The lead, 2026-12-29 02:50

> The plan takes the bar and every guessed time off Planning and the conversations, and gives the reply being written the queue's look. There is one choice for you, about the Overview.
>
> ```json
> {"title": "Planning: no guessed times, and the reply being written looks like the queue's work",
>  "points": [
>   {"n": 1, "title": "The bar is a guess, and it goes",
>    "answer": "You're right. The bar compares the time spent with the average of the last 20 replies, so it knows nothing about the reply being written. Over the last 200 replies the average was 2.4 min, but they ran from 0.1 to 10.2 min, and only 70 were within 30% of that average.",
>    "action": "Remove the bar and the line under it, \"1 min of about 2 min (a reply's usual length)\".",
>    "outcome": "ticket", "proposal": "f480-plan"},
>   {"n": 2, "title": "The reply being written looks like the queue's row at work",
>    "answer": "I read \"the planning and the queue\" as the board and the queue, which already share one look: an orange frame, tint and glow, and a filled \"Working now\" tag with a breathing lamp. The row on your desk and the line at the top of the conversation get the same. The mock-up shows it next to the queue's row. I haven't opened it in a browser.",
>    "action": "Use the queue's own style for both, and delete the separate one Planning had.",
>    "outcome": "mockup", "proposal": "f480-mockup"},
>   {"n": 3, "title": "The other time estimates go too",
>    "answer": "\"About 1 min left\", \"any minute now\", \"3rd in line · about 4 min\" and \"about 6 min for all\" all come from the same average. They go from Planning, the conversations and the Overview's \"being revised\" lines. What is known stays: how long the reply has been running, its place in line, and when Claude's limit resets.",
>    "action": "Stop working out a reply's time at all, and remove the code behind it.",
>    "outcome": "ticket", "proposal": "f480-plan"},
>   {"n": 4, "title": "F33, overview now check-all how long, would add the same guess to the Overview",
>    "answer": "In October you asked for the time left on the Overview's Now card, and two tickets for it wait in the queue. For jobs they would use this same average, which is no better there: 56 of the last 200 developer jobs were within 30% of it. I suggest Now says only how long the work has been running, check-all included, which was the first half of your note. It's the choice in the plan.",
>    "action": "Choose in the plan. My pick rewrites F33's two waiting tickets.",
>    "outcome": "question", "proposal": "f480-plan"}
>  ],
>  "proposals": [
>   {"id": "f480-mockup", "kind": "mockup", "title": "Planning and a conversation while the lead writes, today and proposed",
>    "path": ".softfield/cards/f480-mockup/working-now.html",
>    "key_points": [
>     {"n": 1, "title": "Same look as the queue", "text": "The row on your desk and the conversation's top line get the orange frame, tint, glow and \"Working now\" tag. The \"The factory now\" tile gets the tag only, because the framed row is on the same page.", "flag": false, "kind": "info"},
>     {"n": 2, "title": "The frame replaces the dashed edge", "text": "A row being worked on is no longer dashed; rows waiting in line still are. On a starred row the orange frame also replaces the pink side, and its stamp and star button stay. A blocked ticket keeps its red side.", "flag": true, "kind": "attention"}
>    ]},
>   {"id": "f480-plan", "kind": "plan", "title": "Planning: no guessed times, and the reply being written looks like the queue's work",
>    "path": ".softfield/cards/f480-the-planning-timing-slider-when-lead.md",
>    "key_points": [
>     {"n": 1, "title": "Three tickets", "text": "Two for developers: take the guessed times and the bar out, then give the reply being written the queue's look. One small one for the lead: rewrite F33's waiting tickets.", "flag": false, "kind": "info"},
>     {"n": 2, "title": "This undoes part of F84, Coming says which reply the lead is writing, and when each other one comes", "text": "F84 added the bar and the \"about N min\" words. Its other half stays: which reply is being written, and the order of the others.", "flag": true, "kind": "info"},
>     {"n": 3, "title": "One \"until about\" stays on Planning", "text": "When Claude's week holds lead tickets, the \"Over pace\" plate says \"lead tickets wait until about\" a day and time. It is worked out from the week's pace and its reset, not from how long past jobs took, and it is the only place on the page that says when they start again. Comment here if you want it gone too.", "flag": false, "kind": "attention"},
>     {"n": 4, "title": "Place this card above F33 on the board", "text": "F33, overview now check-all how long, is already in line. If its tickets run first, the Overview gets the guess, and taking it out needs another ticket.", "flag": false, "kind": "attention"},
>     {"n": 5, "title": "What the Overview's Now card says about time", "text": "F33's tickets are planned to show how long the work has been running and a guess of the time left.", "flag": true, "kind": "choice",
>      "options": [
>       {"label": "Running time only", "text": "Now says \"Running for 3 min\" for jobs and for check-all, with no time left. F33 also no longer needs a new table of past check-all times."},
>       {"label": "Time left for check-all only", "text": "Jobs say how long they have run; check-all, the gates and the warm-up also say about how long is left. They repeat the same work, so the guess may be better, but nobody has measured it yet."},
>       {"label": "Keep F33 as planned", "text": "Now shows a time left for everything, jobs included. The plan loses its ticket on F33."}
>      ], "pick": 0}
>    ]}
>  ]}
> ```
>
> (the reply's json block was not read: proposal f480-plan's key point 2 is flagged, so it needs a look: its kind isn't info.)
>
> Proposals:
> - F480 mock-up: the reply being written looks like the queue's work (mockup)

## The owner, 2026-12-29 02:53

> Bad json again it's the third time, plan a fix for that so it doesn't happen again

## The lead, 2026-12-29 02:56

> The fix for the unread replies is drafted. This reply adds it to F480's plan, and lists again the plan and mock-up you couldn't open last time.
>
> 1. **Why it happened again**: My last reply marked one key point both "flagged" and "nothing to do", which contradict each other. The runner drops every point and button for one such slip. It has happened 5 times in 1,539 replies, 3 of them in the last two weeks: this same slip on F453 yesterday and here today, and a stray comma on M17 on 15 December. My instructions already forbid the slip, so more wording won't fix it.
>    Action: Fix it in the runner, not in the instructions.
> 2. **The fix: read it, or ask me again**: A point marked both ways is read as "needs a look", the safe reading, and the rest of the reply shows. For any other fault, the runner tells me what is wrong and I send the reply again, once, before you see anything. That covers all five past cases. You would still see raw text if my second try is broken too, or if Claude's limit stops it.
>    Action: One lead ticket, added to this card's plan so that you approve once. It covers a new project's setup replies too.
> 3. **The bar and the guessed times go**: You're right that the bar is fake: it compares the time spent with the average of the last 20 replies. Of the last 200 replies, only 70 were within 30% of the average. "About 1 min left", "any minute now" and "about 6 min for all" come from the same average. What is known stays: how long the reply has been running, its place in line, and when Claude's limit resets.
>    Action: Remove the bar, the guessed times and the code behind them, from Planning, the conversations and the Overview's "being revised" lines.
> 4. **The reply being written looks like the queue's row at work**: It gets the orange frame, tint and glow, and the "Working now" tag with its lamp, on your desk and at the top of the conversation. I haven't opened the mock-up in a browser.
>    Action: Use the queue's own style, and delete the separate one Planning had.
> 5. **F33, overview now check-all how long, would add the same guess to the Overview**: In October you asked for the time left on the Overview's Now card, and two tickets for it wait in the queue. For jobs they would use this same kind of average: 56 of the last 200 developer jobs were within 30% of it. I suggest Now says only how long the work has been running.
>    Action: Choose in the plan. My pick rewrites F33's two waiting tickets.
>
> Proposals:
> - Planning and a conversation while the lead writes, today and proposed (mockup)
> - Planning: no guessed times, and the lead's replies are always read (plan)
