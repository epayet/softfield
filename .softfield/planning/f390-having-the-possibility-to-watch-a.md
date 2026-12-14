# F390: Watch a job live on its page: thinking, text and tool calls, as in a terminal

The planning thread behind F390's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 13:30

> having the possibility to watch a ticket being worked on live would be interesting, whether that's opencode or claude, seeing the thinking live and the text the same way that happens in a terminal, but on the web would be interesting. a bit like the project live docker lines

## The lead, 2026-12-14 20:06

> I've drafted a plan for F390: a mock-up and four tickets. A running job's page gets a Live box that adds what the agent thinks, says and runs every 5 s, and the Overview's Now plate gets a "Watch live" link to it. Claude jobs can't show their thinking, as point 3 explains.
>
> 1. **Most of this exists already, it just isn't shown**: Both agents already write their output to the job's log file line by line as they work, and the runner records where that file is when the job starts (job 3783, this reply, has it now). OpenCode also keeps the model's thinking in its own database, which the runner already reads every 30 s. So the dashboard only has to read and format what's on disk. Nothing in the runner changes: no new table, setting or job kind.
>    Action: The plan: one lead ticket for the reader, three developer tickets for the page.
> 2. **Where you watch it: the job's own page, like an app's Logs box**: A job's page (/jobs/N) gets a Live panel at the top. It uses the same box as an app's Logs box on Projects (the 'docker lines' you mentioned) and adds new lines every 5 s. It stays at the bottom unless you scroll up. On the Overview's Now plate, 'job N ›' becomes 'Watch live ›'. Once a job ends, the same box shows its whole transcript and stops refreshing, so you can read back what any old job did. Each kind of line has its own mark (thinking in italics, ▸ for a tool and what it ran on, └ for the first lines that came back), and the panel says what each mark means. Softfield takes pictures, so the review will photograph /jobs/3769 and / against the mock-up.
>    Action: See .softfield/cards/f390-mockup/live-box.html. It shows Today and Proposed side by side on a wide screen, with a switch on a phone. The example is job 3769 (Qwen on f382-04) with its real tool calls.
> 3. **You'll see Qwen's thinking, but not Claude's**: OpenCode stores the developer's thinking in its database as it goes, so Qwen's thinking shows up live. Headless Claude writes every thinking block empty, with only a signature: all 11 were empty in planner job 3782's log. Several Claude Code issue reports describe the same thing (https://claudeissues.com/issue/80649-bug-thinking-blocks-arrive-empty-signature-only-reasoning-invisible-in-ui-and-lo, https://claudeissues.com/issue/20127-bug-stream-json-output-mode-no-longer-includes-thinking-blocks-since-v2-1-8). I found no setting that turns it back on. On a lead or planner job you'll see Claude's text and every tool call, with a 'thinking…' line where it thought.
>    Action: Nothing to build. Look again if Claude Code changes this (D4).
> 4. **A new line every 5 s, not letter by letter**: A terminal prints word by word. Doing that on the web would need two things. Claude would have to write partial messages, which makes its logs many times bigger. And the dashboard would need a push connection, which it doesn't have: every page polls. For a look from your phone, one line per step every 5 s shows the same story, so I'd keep polling. Developer tool lines appear when each call finishes, because that's when OpenCode writes them.
>    Action: Keep the 5 s refresh (D3). Live streaming would be a card of its own if you want it later.
> 5. **Tool output is cut short, and the box shows what the agent read**: A Read of a 3,000-line file would fill the box. So each tool is one line with its target ('read tests/…/test_thread.py 2970–3069'), plus at most the first 3 lines it got back, and every line stops at 600 characters. The box shows what the agent read, which is what's already in the log files on disk. The dashboard is only reachable on your home Wi-Fi, so nothing new is exposed. Log text is escaped, so a log can't put a script on the page.
>    Action: Built into f390-01 and f390-03.
> 6. **Copilot jobs only show at the end**: Copilot writes its log once, when it finishes, so its box stays empty until then. The rare Copilot jobs (pre-reviews, stand-in checkpoints) aren't worth changing how the runner calls Copilot.
>    Action: Nothing.
> 7. **What it builds on and what it costs**: It builds on the job logs, OpenCode's database and the Logs box's look. The Logs box's 'stay at the bottom' code moves from the Projects page's script into the shared one, so both boxes use the same code (D5). Nothing becomes removable. The cost is one lead ticket for the reader, since it's the joint between both log formats (about $0.35–0.66 on Sonnet), and three small developer tickets. It also helps you see why a developer attempt goes wrong while it happens.
>    Action: f390-01 (lead), then f390-02, f390-03 and f390-04 (developer).
>
> Proposals:
> - F390: the Live box on a job's page, and Watch live on the Now plate (mockup)
> - F390, Watch a job live: plan and four tickets (plan)
