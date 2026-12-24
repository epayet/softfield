# ADR 64: A pause stops the job in hand

- **Status:** Accepted (by the owner, 2026-12-24)
- **Date:** 2026-12-24
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 54](54-pause-holds-planning.md) item 3 ("A pause starts at the end of the running job"), [ADR 22](22-one-visible-queue.md) item 5 ("A running job is never stopped"), and [F124](../cards/f124-pause-one-project-from-the-projects.md) D1's "The job running when it takes finishes". Nothing else in ADR 54 changes: while paused nothing starts, what the owner sends waits for the resume, and a resume needs a clean main.
- **Evidence:**
  - The owner, 2026-12-24, on F420: "Now that we can safely skip jobs let's make the pause button do the same and be able to pause fast and play back where it was safely".
  - Of the 11 pauses since 1 December, half took more than 24 minutes to take hold, the longest 101. In 5 of the 11 the owner had pressed Resume before the pause ever took.
  - The six skips pressed since F381 were each taken in 2 to 24 seconds, and every skipped job went on later.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **Pause stops the job in hand,** whatever it is (a developer's attempt, a lead ticket, a review's round, a reply to the owner), as Skip does (F381, F416): its processes stop, its work goes on its branch, a Claude job keeps its session, and no attempt is lost. The factory is then paused, on a clean main.
2. **What is never cut:** a result already going to main. The pause takes hold when that is done. Copilot's pre-review (under 2 minutes) and the runner's own checks between jobs also end first.
3. **Resume goes on where it was.** What the owner sent during the pause is applied and answered first, as today (ADR 54); then the stopped job goes on at its own place in the line, not passed over as a skipped one is. If the owner had started it with "Run this now", it goes first again.
4. ⚑ **A project's own Pause** (the Projects page) stops the job in hand the same way when it is that project's. A planning reply goes on, since a project's pause lets its planning go.
5. **The runner looks for the owner's Pause, Skip and Run this now every 5 seconds** while a job runs, not every 30.

## Open question for the owner
- **Keep a "Pause after this job" as well?** Recommended: no. One button with one meaning; a stopped job loses little, and F420 removes the main loss (the local model's conversation). The alternative is a second sign in the top bar, or a long press.

## Alternatives turned down
- **Freeze the job's processes and wake them at the resume:** nothing would be lost, but the folder would stay on the job's branch with half-made edits, so it wouldn't be safe to work in (ADR 54's reason), and Claude's connection would drop.
- **Skip, then Pause, by hand:** two presses in two places, and the skipped job loses its turn.

## Consequences
- A pause pressed by mistake costs the job a stop and a restart, where today it cost nothing if resumed at once.
- A stopped local attempt keeps its files but today starts a new conversation. F420's ticket 04 lets it go on in the same one; until that is built, a pause can cost the minutes it had spent reading.
- A review stopped during a round runs that round's end-to-end tests and pictures again when it comes back (F416 D3).
