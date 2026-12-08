# F195: Why the local model fails, and a clogged model says so

The planning thread behind F195's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-02 17:43

> I've reduced the context window size recently due to hardware limiation for Qwen. How are models doing on that for projects? How is that changing with project getting bigger. It'll be good to include in reports. I keep being suggested to do bug-48 to skip when local model takes too long and fails, I'm more interested in knowing why it's failing, seems like the local model is not doing well atm

## The lead, 2026-11-02 20:54

> You were right to want the cause rather than bug-48. It's GPU memory: Qwen doesn't even load today, with 'cudaMalloc failed: out of memory'. The plan and its mock-up are below for your approval, and we can bring Qwen back together.
>
> 1. **Why it's failing**: On 29 Oct writing fell from 24 tokens a second to 3.8, then 1.7, and 35 of 38 attempts stopped at the 20-minute limit. That is the machine, not the tickets: difficulty-2 tickets stopped the same way, and context stayed far under the cap.
>    Action: Nothing.
> 2. **Your screens theory holds**: With no model loaded, the desktop holds 1.7 GB of the 8 GB, remote desktop up to 0.9 GB, Chrome up to 0.7 GB. Fractional scaling drew about 26.5 million pixels for 12 million real ones. Today's load failed needing 861 MB more.
>    Action: Free memory: Chrome's hardware acceleration, remote desktop, whole-number scaling. Your settings stay yours.
> 3. **The reduced context**: Not what broke it: 28 Oct ran at full speed on 128,768. Before that, 27 Oct's 0 of 13 did hit the old cap, up to 183,785 of 183,808 tokens, so the cut wasn't free for big tickets.
>    Action: Nothing.
> 4. **Project size**: It matters, separately. Before the slowdown: 53 of 60 on Travel Companion, 54 of 127 on Softfield, whose files reach 240 to 324 KB.
>    Action: A report section, f195-03.
> 5. **bug-48**: Removed. It only reacted after tickets had failed twice, and would have hidden this.
>    Action: f195-01 replaces it.
>
> Proposals:
> - F195: why the local model fails, and a clogged model says so (plan)
> - F195 mock-up: a clogged local model (mockup)

## The lead, 2026-11-02 21:49

> Qwen is back at full speed, on the settings you chose on 2 Nov: main model with vision, context about 97k, KV cache on the GPU at Q8. Writing 25 to 30 tokens a second, reading about 320, up to 67k tokens. Free GPU memory is thin (145 to 275 MB), and the vision part logged a 248 MB memory error at load, so try an image before relying on it. A real ticket still has to confirm it. The plan and mock-up are updated: the panel's steps no longer ask you to close apps.

## The lead, 2026-11-02 22:28

> This is your original note again, with nothing new in it, so the earlier answers stand. Checking the plan against tonight's fix turned up three things to correct.
>
> ```json
> {"points": [
>   {"n": 1, "title": "Your note", "answer": "Your questions were answered earlier on this thread: GPU memory is what broke Qwen, the reduced context isn't, and project size matters separately. No local ticket has run since 30 Oct, so tonight's speed still has to be confirmed by a real ticket.", "action": "The first developer ticket after your approval is that check. Nothing to do now.", "outcome": "info"},
>   {"n": 2, "title": "A clogged model could have passed as healthy", "answer": "With the KV cache in system memory, Qwen wrote 7.5 tokens a second at 8k of context and 2.0 at 99k, against a normal of 25 to 30. The plan's limit of a quarter of normal would have let 7.5 through, so I'm raising it to a third. A short reading can still flatter a model that slows as context fills, so a third is a first setting, to check against real tickets.", "action": "Changed in decision D1 and f195-01.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 3, "title": "Tonight's load would have counted as a failure", "answer": "The load that works logged a 248 MB memory error from its vision part. The plan looked for 'out of memory' in the load's error text, which could have held your tickets while the model was working. Now only a load that actually fails counts. If your first picture fails, that's a separate problem and this check won't show it.", "action": "Changed in decision D3 and f195-01.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 4, "title": "The report would have shown the wrong speed", "answer": "Tokens divided by job time also counts reading and tools. It gives 5.5 a second for 28 Oct, when the model was writing at 24, and 0.6 for 29 Oct. The report will now show that figure as 'tokens per second of job time', by project and week. 'Writing speed' will come only from the new readings, by week, so weeks before them show none.", "action": "New decision D5; f195-03 now follows f195-01.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 5, "title": "The plan waits for your approval", "answer": "The mock-up hasn't changed since the last update. These corrections don't change how the bar or the panel look. Tickets can't start until you approve.", "action": "Approve the plan and the mock-up when you're happy with them.", "outcome": "mockup", "proposal": "f195-mockup"}
> ],
> "proposals": [
>   {"id": "f195-plan", "kind": "plan", "title": "F195: why the local model fails, and a clogged model says so", "path": ".softfield/cards/f195-i-ve-reduced-the-context-window.md", "key_points": [
>     {"n": 1, "title": "Measure at the warm-up", "text": "One short timed generation. Below a third of its normal, or a failed load, means clogged. A logged memory error on a load that works doesn't count. LM Studio's settings are only read.", "flag": true},
>     {"n": 2, "title": "Wait and retry", "text": "Local tickets wait, each pick measures again, and they go on by themselves. Lead tickets carry on, and no Claude is spent. It replaces bug-48.", "flag": false},
>     {"n": 3, "title": "Clogged, and why, on the dashboard", "text": "The top bar and the floor say what's clogged and why; tapping shows the readings, GPU memory by what uses it, and two steps that don't ask you to close apps.", "flag": false},
>     {"n": 4, "title": "The report", "text": "A local-model section in softfield report: pass rate, tokens per second of job time and peak context against the cap by project and week, plus writing speed by week from the new readings.", "flag": true}
>   ]},
>   {"id": "f195-mockup", "kind": "mockup", "title": "F195 mock-up: a clogged local model", "path": ".softfield/cards/f195-mockup/clogged.html"}
> ]}
> ```
>
> (the reply's json block was not read: proposal f195-mockup has no list of key_points.)

## The lead, 2026-11-04 01:03

> Merged F212 here: Bring back F195's tickets: when the local model is slow or…

## The owner, 2026-11-04 01:03

> From F212, merged here:
> Bring back F195's tickets: when the local model is slow or won't load, its tickets wait and it checks again at each pick, and the top bar says why. The drafts and mock-up are on plan/f195; bug-48 was deleted because this replaced it. Check them against main before reusing them.

## The lead, 2026-11-04 01:13

> The drafts couldn't be reused as they were: main and real tickets have moved on since 2 Nov. I've reworked the three tickets and the mock-up, and all three tickets pass pre-flight. I couldn't open the mock-up in a browser from here, so its drawing and switch are untested.
>
> ```json
> {"title": "Why the local model fails, and a clogged model says so",
> "points": [
>   {"n": 1, "title": "Qwen on real tickets since 2 Nov", "answer": "It's working again. Since 11:06 on 3 Nov, 4 of 13 attempts passed, all on Softfield: 4 tickets through, 2 failed all three attempts, 1 still open. What holds it back now is big tickets, not speed: four attempts came within 1,200 tokens of the cap, and four hit the 75-minute limit.", "action": "The new report section tracks this. Nothing else for now.", "outcome": "info"},
>   {"n": 2, "title": "The context cap is now 130,304", "answer": "On 2 Nov, at 97,536, f187-02 failed 3 of 3 attempts, two of them reaching about 97,300. From 3 Nov the loaded cap reads 130,304, with no out-of-memory crash since. I've taken that as your choice and left it alone. Your notes still say about 97k.", "action": "If you didn't raise it, say so here and I'll look into why it changed. If you did, I'll update the note.", "outcome": "question"},
>   {"n": 3, "title": "Main already changed what a failed warm-up does", "answer": "When Qwen's engine crashed on 3 Nov, all three projects' runs stopped. A fix on main now keeps the runner up, but the attempt still goes ahead and fails, which wastes it. The ticket replaces that with a hold, and the runner stays up.", "action": "Changed in f195-01.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 4, "title": "Checking only at the pick would miss most of the waste", "answer": "Attempts 2 and 3 run with no pick between them, and 29 Oct's attempts stopped at the limit one after another. So it also checks before every attempt, ahead of any direction from Claude. If it finds a clog there, the ticket goes back with its attempt not counted and its branch kept.", "action": "New in decision D2 and f195-01.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 5, "title": "Every 5 minutes, not at each pick", "answer": "Your note says it checks again at each pick, but an idle runner picks every 5 seconds. Trying that often to load a model that won't load would fight for the GPU you also use. So a clogged model is checked every 5 minutes, and a healthy one only before a local attempt.", "action": "In decision D2. Tell me if you'd want it shorter.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 6, "title": "A crash doesn't always say 'out of memory'", "answer": "On 3 Nov LM Studio answered 'Channel Error', though the cause was GPU memory. So the strip only says out of memory when the error does. Otherwise it reads: Local model isn't answering, with LM Studio's own words. The panel still shows GPU memory by what uses it.", "action": "Changed in decision D3, f195-01, f195-02 and the mock-up.", "outcome": "mockup", "proposal": "f195-mockup"},
>   {"n": 7, "title": "The clog gets its own row in the top bar", "answer": "This changes the design you saw. The bar has one status line, and it should keep naming what's running, because lead tickets carry on through a clog. A phone also hides those words. So the clog is a strip under the hazard stripe that shows on every page, and tapping it opens the panel. The floor shows a clog sign on Qwen while the lead's machine keeps working. The mock-up is redrawn from today's bar, and its amber dot and Reading row are gone: we only measure writing speed.", "action": "New decision D6, f195-02 and the mock-up.", "outcome": "mockup", "proposal": "f195-mockup"},
>   {"n": 8, "title": "This won't explain every stall", "answer": "Two attempts on 3 Nov were stopped at the 20-minute no-edit limit, after 12 and 16 minutes inside a single model request. The next attempt on one of those tickets, moments later, passed. A short reading before an attempt wouldn't have caught either one, and I don't know the cause yet.", "action": "The report counts these stops. If they keep coming, the next step is recording speed during each attempt, as a card of its own.", "outcome": "ticket", "proposal": "f195-plan"},
>   {"n": 9, "title": "The review's pictures probably won't show a clog", "answer": "The before and after pictures come from a copy of the metrics database, which won't have a clogged reading unless Qwen is clogged that day. The page is listed for them anyway, but the strip and the sign are really proven by the tests and the mock-up.", "action": "Nothing to do. The review should say this rather than count the pictures as proof.", "outcome": "info"},
>   {"n": 10, "title": "Where it goes on the board", "answer": "I'd put this card right behind F187, Store every time in UTC. Every developer ticket currently goes to Qwen, since no cloud agent is listed, so one crash still costs attempts until this lands. Its place on the board is yours to set.", "action": "Drag it there when you approve.", "outcome": "question"}
> ],
> "proposals": [
>   {"id": "f195-plan", "kind": "plan", "title": "F195: why the local model fails, and a clogged model says so", "path": ".softfield/cards/f195-i-ve-reduced-the-context-window.md", "key_points": [
>     {"n": 1, "title": "Measure after the warm-up", "text": "One short generation gives the writing speed. Below a third of normal, or a warm-up that fails, means clogged. A load that works never counts, even with a memory error in its log. LM Studio's settings are only read.", "flag": false},
>     {"n": 2, "title": "Wait and retry", "text": "Local tickets wait, checked at the pick and before every attempt, and every 5 minutes while clogged. An attempt that finds a clog isn't counted, no Claude is spent, and lead tickets carry on. It replaces bug-48 and the 'attempt goes ahead' fix now on main.", "flag": true},
>     {"n": 3, "title": "A strip under the top bar and a sign on the floor", "text": "The strip and Qwen's clog sign say what's clogged and why. Tapping opens the reading, the waiting tickets, GPU memory by what uses it, and two steps that don't ask you to close apps.", "flag": true},
>     {"n": 4, "title": "The report", "text": "A local-model section in softfield report: pass rate, tokens per second of job time, stops with no edit, and peak context against the cap by project and week, plus writing speed by week from the new readings.", "flag": false}
>   ]},
>   {"id": "f195-mockup", "kind": "mockup", "title": "F195 mock-up: a clogged local model", "path": ".softfield/cards/f195-mockup/clogged.html"}
> ]}
> ```
>
> (the reply's json block was not read: proposal f195-mockup has no list of key_points.)
>
> Proposals:
> - F195 mock-up: a clogged local model (mockup)

## The lead, 2026-12-08 12:22

> Merged F367 here: The owner asked for slow local attempts to be stopped early and their tickets held, then asked whether f350-01 really went that way and whether the speed can be measured without opening LM Studio. What the lead found before the merge: yes, it can. Every local attempt's OpenCode log (opencode-N.jsonl) has a time and a token count on each step, so reading speed and writing speed come apart. On f350-01 (5 Dec), the model wrote about 8 to 11 tokens a second, against about 21 to 25 on f364-01 (8 Dec). Reading was about ten times slower: each step waited 2 to 10 minutes before it started, against 7 to 40 seconds on 8 Dec. So the '1 token a second' in the note is the job's total written tokens over its 20 minutes, with the reading time folded in. The model was really slow, but mostly in reading. f327-01's three attempts on 1 Dec went the same way. Still open: why it was slow that afternoon, and the plan for it on F195.

## The owner, 2026-12-08 12:22

> From F367, merged here:
> When a local attempt writes under about 1 token a second (f350-01 wrote 503 tokens in 20 minutes on 5 Dec, against about 15 a second today), stop it early, record "model slow" with the speed, and hold the developer tickets until the speed is back, instead of spending three attempts and an escalation on a ticket that was fine. From F350's review. -- edit: is that what really happened? Do we have metrics on token per second without looking at LM studio?

## The lead, 2026-12-08 12:31

> I've answered your two questions from f350-01's own log and changed F195's plan so it can stop an attempt while it runs, as your F367 note asks.
>
> 1. **Yes, it really happened, but mostly in reading**: f350-01's first attempt on 5 Dec waited 4.8 minutes for its first answer on a 15,519-token prompt (about 54 tokens a second). Its second step waited 10.4 minutes for 31,374 tokens (about 50 a second, nothing taken from the cache). It then wrote 275 tokens in 32 seconds (8.5 a second). Normal at the time was about 320 for reading and 25 for writing. So reading ran about six times slower and writing about three times slower. Attempts 2 and 3 went the same way, and so did f327-01's three attempts on 1 Dec (about 1,400 tokens in 20 minutes each). The '1 token a second' is 503 tokens divided by the whole 20 minutes, with the reading time folded in. Why it was slow that afternoon is unknown: nothing recorded the GPU's memory then.
>    Action: Written into the card as 'What f350-01 showed'. D3 records the GPU's memory with every slow reading, so next time we will know why.
> 2. **Speed without LM Studio: in the logs, not yet in the metrics**: Every local attempt's OpenCode log (opencode-N.jsonl) has a time and a token count on each step, so reading and writing speeds can be told apart without opening LM Studio. The metrics database only keeps each job's total tokens, start and end. That is why its numbers give the misleading '1 a second'.
>    Action: Ticket f195-04: every local job stores its own reading and writing speed, taken from its log (two new columns on jobs), and older jobs get them from their logs where the logs are still on disk. The report (f195-03) uses these and no longer divides tokens by job time.
> 3. **Your rule as written wouldn't have fired; watch reading speed too**: Writing never went below 8 tokens a second, so 'under about 1 token a second' only catches it if you count the whole job's time. That count would also stop healthy attempts that spend minutes reading a 100k-token prompt. The real signal was reading at a sixth of normal. The check F195 already planned before each attempt measured writing only, so at 8.5 against 25 (just above a third) it would have let f350-01 through. I've changed D1: the check now also measures reading speed, on a prompt of about 4,000 tokens that starts with a fresh nonce so the cache can't answer it. Falling below a third of normal on either speed holds the tickets.
>    Action: D1 and ticket f195-01 changed.
> 4. **Stop a slow attempt while it runs (your ask)**: New D7: while an attempt runs, the runner reads its log on the same tick that already stops attempts for 'no edit', 'repeating' and 'lost what it read'. From minute 3, if finished steps are reading or writing below a third of normal, or one step has waited longer than its prompt should take, it stops the attempt as 'model slow' and records both speeds. The attempt isn't counted, and no direction or escalation is queued. The developer tickets then wait, and the model is checked again every 5 minutes until it is back to normal (D2). f350-01 would have stopped at about minute 5 of attempt 1, with no attempt spent and no escalation. The 20-minute no-edit stop stays, for a model that is fast but lost. Risk: the third-of-normal threshold is a first setting, and it never stops anything until there are three good readings to set the normal.
>    Action: New ticket f195-04 (lead), after f195-01 and before the report.
> 5. **Mock-up updated for the new case**: The panel shows reading speed beside writing speed. The strip gets a third wording, using f350-01's real numbers: 'Local model slow: f350-01 stopped at minute 5, reading 54 tokens a second, normally 320. Its tickets wait'.
>    Action: Ticket f195-02 builds it from .softfield/cards/f195-mockup/clogged.html.
>
> Proposals:
> - F195: a slow local model stops its attempt, holds its tickets and says why (plan)
> - F195 mock-up: a clogged local model (mockup)

## The owner, 2026-12-08 19:01

> I sent back your proposal “F195: a slow local model stops its attempt, holds its tickets and says why” (f195-plan).
>
> Check this against main as it is now: renumber what is taken, drop what is done or gone, and update the tickets.

## The lead, 2026-12-08 19:02

> I checked the plan against main as it is now. Main has no changes to the local-model, report or dashboard code since my last draft, and nothing in the plan is already done. Two references were out of date, and I've fixed them.
>
> 1. **The warm-up and the hold moved to another file**: On main, the warm-up, `_develop`, `run_task` and `waits_for_main` are now in runner/developer_job.py, not runner/loop.py. The warm-up's 'failed, but the attempt goes ahead' code from f70c0845 is the `except` in `_develop`. `_idle_line`, `_held` and the pick are still in loop.py.
>    Action: Tickets f195-01 and f195-04 now name runner/developer_job.py in their files and Context, and D2 in the card says where each part lives.
> 2. **Numbers and the rest are unchanged**: f195-01 to f195-04 are taken by no other ticket (ready, done or blocked). No part of the plan is already on main: nothing measures reading or writing speed, records the GPU's memory or stops an attempt as 'model slow'. The test f195-01 rewrites, `test_a_failed_warm_up_costs_no_run_and_the_attempt_goes_ahead`, is still in tests/runner/test_loop.py. Every name ticket f195-02 relies on still exists: `top_bar`, `bar_status.html`, `live.html`, `_wait` in line.py and the clog drawing in factory.js. All four tickets pass pre-flight.
>    Action: Nothing.
> 3. **The Agents page's 'tokens a second' is the misleading kind**: factory_dashboard/agents.py divides all of an agent's tokens (read, cached and written) by its job time. That gives one number that is neither reading nor writing speed: the same mix that made f350-01 look like 1 token a second. Once f195-04 stores each job's two speeds, that column could show them instead. I've kept it out of F195 so the card stays on one theme.
>    Action: Plant it if you want it, ready to paste: 'Agents page: show the local model's reading and writing speeds (from F195's per-job speeds) instead of tokens over job time.'
>
> Proposals:
> - F195: a slow local model stops its attempt, holds its tickets and says why (plan)
