# Milestone F277: A project's setup goes before every other job the runner could pick

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f277-why-did-the-runner-decide-to-start`. Report: [`.softfield/reviews/f277-why-did-the-runner-decide-to.md`](../reviews/f277-why-did-the-runner-decide-to.md).
> Planted by the owner on 2026-11-19.

## Notes
why did the runner decide to pick a planner task rather than a setup task. setup is more important

## What happened (2026-11-19)
From the metrics database (`work_queue`, `jobs`, `runs`):
- 16:04:54: one batch of the owner's requests, applied in Softfield's turn, started duck-ascii-test (its `setup` row 884) and queued the reply on F275 (row 885).
- 16:05:16 to 16:07:51: Softfield's planner answered F275. duck-ascii-test had no session yet: `run_projects` reads the projects only at the start of a round, so the turn that applied the request ran its own queued job.
- 16:07:52: duck-ascii-test's session opened (run 1014), first in the projects' order (priority 1, Softfield 5).
- 16:08:15 to 16:10:29: Softfield's planner answered F276 anyway, queued at 16:07:59 in the same round. Why the duck's second pass picked nothing is not yet known: its run log is the place to look.
- 16:10:37 to 16:12:41: the setup ran, about 2 minutes.

waifu-gallery's setup waited the same way at 09:47 (behind F122's reply).

## Decisions
- **D1. A setup goes first.** In a round of `softfield run`, a project being set up (paused "setting up") with an open `setup` row runs it before the fast lane and before every project's planner replies, last attempts, checkpoints and tickets. Only the row the owner pressed Run this now on goes before it (F415 D4). This changes the setup's place in ADR 48 item 4 ("in the planner's place") and is ahead of ADR 35 item 2's fast lane. A setup is short (about 2 minutes on Opus) and the owner is watching the Projects page for it.
  - **The owner's pause holds it** (changed 2026-12-26): ADR 54 item 1, accepted six days after this plan was drafted, says no setup job starts while paused. The first version said the pause didn't hold it.
- **D2. A project started mid-turn ends the round.** When applying the owner's requests starts a project, that round runs nothing more: the next one follows at once, reads the projects again, and the setup goes first (D1).
- **D3. The second skip stays unexplained, and is dropped as a fix** (changed 2026-12-26). The blocked run couldn't reproduce it: on today's code, a set-up project first in the order runs its setup before another project's ordinary reply. D1's pass comes before every other turn, so the same round would run the setup whatever the cause was.
- **D4. The queue shows it where it goes** (added 2026-12-26). In the factory's plan (`factory_plan`) a setup is the first line, in the fast lane's group, with its own reason. The Queue page draws that group first already, so its template doesn't change.

## The blocked run (2026-12-26)
`f277-01-setup-goes-first` ran on Sonnet for under 3 minutes ($0.90), changed nothing and said why in its log (`.softfield/var/runs/20261226-001130/`); the runner's block kept only "the lead ticket changed nothing". Its reasons:
- the ticket asked for a setup to run while the owner's pause holds, against ADR 54 item 1;
- the "16:07:52 case" had to fail without the change, and it already passes.

What it measured on the unchanged code with a temporary test:

| Case | Does the setup go first today? |
|---|---|
| its project first in the order, an ordinary reply elsewhere | yes |
| its project second in the order | no, the reply goes |
| a starred reply in the other project | no, the reply goes |
| the factory paused | no, nothing starts (ADR 54) |

Read in the code for the rework: `project_round` runs the lane, the starred replies, the queued jobs, then the tickets, each project by project, with no pass for setups. A `work_queue` turn that returns with nothing run doesn't end the round, so D2 needs the round itself to stop. `factory_plan` lists a setup among the jobs, project by project, so it has to follow D1 (D4).
