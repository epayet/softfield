# F331: Resumed Claude jobs write their files where their first prompt said

The planning thread behind F331's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 17:38

> A Claude job that resumes after a limit should be told to move its files to the new run's folder only when the runner reads them there: an escalation's decision lives in the ticket's own logs folder, so the note added for F97's review on 24 Nov makes resumed escalations lose their decision (f199-02 on 26 Nov, and f320-02 is parked the same way now).

## The lead, 2026-12-01 17:57

> I've drafted one lead ticket for F331. It removes the resume note completely instead of narrowing it, because only the review reads its file in the new run's folder, and the runner already moves that file itself.
>
> 1. **You're right, and it happened twice**: On 26 Nov the resumed escalations of f256-02 and f199-02 both wrote `decision.json`, `escalation.md` and `note.md` to the root of the new run's folder (`.softfield/var/runs/20261126-001843/` and `20261126-115035/`). Their decisions were "finish" and "implemented". The runner only looks in the ticket's own logs folder, found no decision there, and dropped them. f256-02 came back through its card's replan, and f199-02 is back in ready.
>    Action: Ticket f331-01.
> 2. **Remove the note instead of narrowing it**: The note helps no job. The review is the only job whose file the runner reads in the new run's folder, and the F97 fix also added `_bring_findings`, which already moves a review's findings out of an earlier run's folder. Escalations, directions and parked checkpoints are all read at their first path, so the note sends their files to the wrong place. Showing the note only to the jobs whose files the runner reads there would mean keeping a list just for a case the code already handles. I recommend removing it.
>    Action: f331-01 removes `RUN_FOLDER_NOTE` and keeps `_bring_findings`.
> 3. **f320-02 will probably lose its decision before the fix lands**: Its escalation is parked with its logs in `20261201-081634/`. A parked escalation resumes at the reset, likely before f331-01 runs, so it will probably drop its decision too and the ticket will be blocked. If that happens, the lead is queued on the thread of F320, A back-to-top button, and lands the branch's work through a replan, as was done for f256-02. To make it less likely, drag F331 to the top of the board.
>    Action: Your call on the board order. Nothing else to do.
>
> Proposals:
> - F331: resumed jobs keep their first prompt's paths (plan)
