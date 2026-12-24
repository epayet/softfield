# F417: Two clean-ups: one name for the part of the line, queue tests use their helper

The planning thread behind F417's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 02:06

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-24 04:18

> Two of the three clean-ups become tickets; the third was already done by an earlier review. Both tickets pass the pre-flight check.
>
> 1. **One argument for the part of the line**: In `runner/loop.py`, `work_queue` gets one argument, `part`: everything, the fast lane, starred replies, or queued jobs. It replaces the three switches, and the runner picks work in the same order as today. The "Run this now" switch stays separate, because it names one row, not a part of the line.
>    Action: Ticket f417-01, for the lead because `runner/` is protected.
> 2. **The thread clean-up is already done**: The early return in `since_review` was removed on 23 December by the review of F406 (The desk's To sign off row). With nothing since the review, it already falls through to `_since_stands`, as the note asks.
>    Action: Nothing to build: no ticket for this line.
> 3. **Two queue tests use the file's helper**: Both tests send their requests with `_asked` and drop the page and plan set-up they never use. They keep their names and still check the same rows.
>    Action: Ticket f417-02, for a developer, tests only.
> 4. **One runner test needs more than a rename**: A test of the fast lane's checkpoint combines two switches in a way the runner never does. With the single argument it would loop for ever, so its fake job has to end the turn. What it checks stays the same.
>    Action: Written into f417-01 as a trap to avoid.
> 5. **Two waiting bug and card tickets get reworded**: bug-67 (a resume starts a new round) and f234-01 (a turn says why it waits) describe the old switches. Left alone, they would send their agent looking for names that no longer exist.
>    Action: f417-01 rewords them in the same change.
>
> Proposals:
> - Two clean-ups: one name for the part of the line, queue tests use their helper (plan)
