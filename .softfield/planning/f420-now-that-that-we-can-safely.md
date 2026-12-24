# F420: Pause stops the job in hand within seconds, and Resume goes on with it

The planning thread behind F420's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 08:58

> Now that that we can safely skip jobs let's make the pause button do the same and be able to pause fast and play back where it was safely

## The lead, 2026-12-24 09:07

> Pause can stop the job the way Skip does. The plan is an ADR, because it changes the accepted rule that a running job finishes first, plus four tickets.
>
> 1. **Yes: Pause stops the job, keeps its work, and Resume goes on with it**: Pause will stop whatever is running, as Skip does: its work goes on its branch, a Claude job keeps its session, and no attempt is lost. Of your 11 pauses since 1 December, half took more than 24 minutes to take hold and the longest took 101. Five times you had pressed Resume before the pause ever took. The six skips so far were each taken in 2 to 24 seconds.
>    Action: ADR 64 for the rule, ticket f420-02 to build it.
> 2. **Do you still want a "Pause after this job" too?**: I recommend no: one button with one meaning, and a stopped job loses little once point 4 is built. The alternative is a second sign in the top bar, or a long press on the same one.
>    Action: Tell me only if you want to keep both. Otherwise Pause always stops the job.
> 3. **After Resume, your messages go first, then the stopped job**: What you sent during the pause is applied and answered first, as today. Then the stopped job goes on at its own place in the line, without losing a turn as a skipped job does. If you had started it with "Run this now", it goes first again.
>    Action: In ticket f420-02.
> 4. **Today a stopped local attempt loses its conversation**: Claude jobs really go on where they were. The local model keeps its changed files but starts a new conversation and reads everything again. Of four tickets skipped mid-attempt, two passed afterwards and two failed twice more and went to Sonnet. That is too few to blame the lost conversation, but it is the main thing a stop loses. Ticket 04 lets the attempt go on in the same conversation, for Skip and Run this now too. OpenCode's command page (https://opencode.ai/docs/cli/) doesn't say how, so the ticket tries it first and builds nothing if the installed version can't.
>    Action: Ticket f420-04.
> 5. **A bug I found: each skip counts as a failure for the local model**: A skipped attempt is stored as failed, and the ratings don't leave it out, though a comment in the code says they do. Five attempts are stored that way so far. With Pause doing the same, every pause would lower Qwen's rating, and the rating helps decide who gets a ticket. The attempt number shown on the pages also climbs after each stop. Ticket 01 fixes both before the pause changes. Ratings already given stay as they are.
>    Action: Ticket f420-01, first.
> 6. **What a pause still waits for**: A result already going to main is never cut. Copilot's pre-review (under 2 minutes) and the runner's own checks between jobs also end first. Everything else stops. The runner will look for your Pause, Skip or Run this now every 5 seconds instead of every 30.
>    Action: In ADR 64 and ticket f420-02.
> 7. **A project's own Pause works the same way**: The Pause on the Projects page has the same long wait today. It will stop the job in hand when that job is the project's own. A reply to you goes on, since a paused project still answers you, and other projects' jobs aren't touched.
>    Action: In ADR 64 and ticket f420-02.
> 8. **The hidden cost: a mistaken Pause now costs something**: Today, pressing Pause and then Resume at once costs nothing, because the job never noticed. After this, the job may already have stopped and has to start up again. A review also runs its end-to-end tests and pictures again. I think that is worth it for a pause that takes hold in seconds.
>    Action: Nothing, unless you want a confirmation on the button. I'd leave it out.
> 9. **No mock-up: only words change on the pages**: The top bar and the Projects page keep their layout. "Pausing after f1-04" becomes "Pausing: stopping f1-04", and the button's title says the job stops and its work is kept.
>    Action: Ticket f420-03. Ask if you want to see it drawn first.
>
> Proposals:
> - ADR 64: A pause stops the job in hand (adr)
> - F420: Pause stops the job in hand, and Resume goes on with it (plan)
