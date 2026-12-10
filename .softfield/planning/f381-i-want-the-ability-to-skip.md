# F381: Skip the job in hand: it stops, keeps its work, and the next job goes

The planning thread behind F381's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 00:15

> I want the ability to skip current job to go to the next one. If I planted something that I want to get in asap, I might want to skip whatever it's doing now. By skipping, I mean going back to it later the same way if the runner was interrupted. I suppose that loses an attempt but that's ok. It's usually developer attempts that I would like to skip as they're slow. There might be a smarter way to pause current attempt and continue later without losing it? Could be future feature

## The lead, 2026-12-10 02:32

> I've drafted the plan for F381: the card's Decisions, two tickets and a mock-up of the Skip button on the Queue page. The tickets pass the ticket check; the mock-up hasn't been opened in a browser.
>
> 1. **What Skip does**: You press Skip on the job that is running. Within a minute the runner stops it, keeps its work on its branch (a lead job also keeps its Claude session), and takes the next job in line. The skipped job then goes back to its place on the board. This is the same recovery the runner already does after a Ctrl-C, but the run keeps going: nothing restarts and no report is written. Today the runner only reads your requests between jobs, which is why Pause waits for the job to finish. Skip is the one request it checks while a job runs, about every 30 seconds. A skip never cuts a merge to main: if it arrives once the job's result is being merged, the runner answers 'too late: it had finished'.
>    Action: f381-01-skip-stops-the-job (lead: runner/ is protected).
> 2. **I'd rather a skip cost no attempt**: You said losing an attempt is fine, but I'd push back. Today the runner counts an interrupted attempt as timed out, and timeouts push a ticket toward a direction from Claude. So skipping a slow developer would make you pay Claude for a direction the ticket didn't need. With almost no extra work, a skipped attempt keeps its number and goes on from its branch. Its next prompt says it was paused to let other work go first, not that it failed. A skipped lead job just resumes its Claude session, as it does after a limit.
>    Action: D3 in f381-01. If you'd rather keep the plain interruption (a lost attempt), say so and I'll drop it.
> 3. **A skip lets the next job through once; it doesn't move your plant up the board**: After a skip, the runner first applies what you've sent, then passes over the skipped job for one pick. A plant's reply from the lead already goes before any ticket, so 'plant, then Skip' gets you the reply within about a minute. Once you approve the plan, though, its tickets run in the board's order. To get them in as soon as possible, drag the card to the top of the board before you press Skip. Otherwise the skip just hands the line to whatever ticket is next. If nothing else can go, the skipped job carries on at once, with its work kept.
>    Action: D4 in f381-01. The button says which row goes next, so you can see where the skip leads before you press it.
> 4. **The button: on the Queue page's Working now panel, not in the top bar**: The mock-up puts a Skip button on the running job's row. Next to it, one line says what it does and what comes next: 'Stops it, keeps its work, and takes row 2: f376-01-say-who-has-the-web'. When you press it, the row shows 'Skipping…' with the dashed orange edge straight away. I left it out of the top bar on purpose. Skipping a 40-minute developer attempt is a choice best made with the queue in view, and a button right next to Pause is easy to hit by mistake on a phone.
>    Action: f381-02-skip-on-working-now (developer), building .softfield/cards/f381-mockup/skip.html. If you want it in the top bar as well, say so.
> 5. **Your smarter pause: resuming the local model's own conversation**: It can be done later. OpenCode can pick up a conversation by its id, and the runner already reads that id, so a skipped attempt could carry on exactly where it stopped. Two costs. First, LM Studio drops the attempt's cached context, so resuming starts by re-reading up to about 97k tokens, which takes minutes on this machine. Second, long conversations are where the local model tends to go in circles. Point 2 already keeps the work and the attempt number, which gets most of the benefit. I'd try a real resume once we can see how often skipped attempts pass on their next go.
>    Action: Kept under 'Later' in the card doc. No ticket now.
>
> Proposals:
> - F381, Skip the job in hand (plan)
> - F381 mock-up: Skip on the Queue page's Working now (mockup)
