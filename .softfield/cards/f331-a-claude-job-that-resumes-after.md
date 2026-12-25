# Milestone F331: Resumed Claude jobs write their files where their first prompt said

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f331-a-claude-job-that-resumes-after-start`. Report: [`.softfield/reviews/f331-a-claude-job-that-resumes-after.md`](../reviews/f331-a-claude-job-that-resumes-after.md).
> Planted by the owner on 2026-12-01.

## Notes
A Claude job that resumes after a limit should be told to move its files to the new run's folder only when the runner reads them there: an escalation's decision lives in the ticket's own logs folder, so the note added for F97's review on 24 Nov makes resumed escalations lose their decision (f199-02 on 26 Nov, and f320-02 is parked the same way now).

## What happens today
- `runner/session.py`, `call_claude`: every job that was interrupted or parked gets `RUN_FOLDER_NOTE` on its resume ("a file your first instructions put in another run's folder goes in this one instead").
- Only the review reads its file from the new run's folder, and it no longer needs the note: `_bring_findings` (`runner/milestone.py`) already moves a findings file left in an earlier run's folder (the F97 fix did both).
- The escalation and the direction write in the ticket's logs folder, which is the run folder of its first attempt (`state.json`'s `parked` keeps it); a parked checkpoint resumes with its first `out`. For all three, the runner reads the old path, and the note sends the file elsewhere.
- Seen twice already: on 26 Nov the resumed escalations of f256-02 (`{"outcome": "finish"}`) and f199-02 (`{"outcome": "implemented"}`) wrote `decision.json`, `escalation.md` and `note.md` to the root of the new run's folder (`.softfield/var/runs/20261126-001843/` and `20261126-115035/`); the runner found no decision in the ticket's logs. f320-02's escalation is parked now with logs in `20261201-081634/`.

## Decisions
- D1: the note goes, not narrowed. The runner already moves the review's findings itself, which is the only file the runner reads in the new run's folder, so the note helps no job and misleads the others. Narrowing it to "only the jobs whose files the runner reads there" would add a list to maintain for a case `_bring_findings` already covers. Builds on `_bring_findings`; makes `RUN_FOLDER_NOTE` removable (removed in f331-01).
- D2: no fallback search for a stray `decision.json`: once the note is gone a resumed session writes where its first prompt said, which is where the runner reads.
