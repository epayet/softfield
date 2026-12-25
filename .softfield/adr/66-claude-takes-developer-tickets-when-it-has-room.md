# ADR 66: Claude takes developer tickets while its week has room to spare

- **Status:** Accepted (by the owner, 2026-12-25)
- **Date:** 2026-12-25
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 58](58-sonnet-takes-what-qwen-would-fail.md) item 1 (Qwen takes attempts 1 and 2 at every difficulty) and [ADR 16](16-claude-window-and-named-milestones.md) item 2 (Claude takes a developer ticket only when no lead work is ready and its 5-hour window is under half used), both only while there is room. Replaces [ADR 17](17-always-on-factory.md) item 1's Sonnet step-up, planned as f4-13 and never built.
- **Evidence:** [F437](../cards/f437-i-think-we-already-have-logic.md), from the metrics database on 2026-12-25:
  - Claude's week reads 11% used with 47% of it left to run; today's pace line is 47%. The meter fell from 72% to 0% overnight, with the same reset on Monday.
  - The twelve weeks before this one each reached at least 99% before their reset, most of them two to four days early.
  - One full 5-hour window is about 8 points of the week. The week's last 10% (17 hours) holds three or four windows: about 27 points at most.
  - The line runs one job at a time. Since 1 December Qwen held it for 214 hours over 328 tickets, about 39 minutes a ticket. A Sonnet attempt takes about 4 minutes and $0.44 to $0.52.

## Context
- Today's rules only slow Claude down: over the pace line, lead tickets go last (ADR 50). Under it, nothing speeds up.
- A developer ticket costs Claude little. What wastes the allowance is the time Qwen holds the line, when no Claude job can run.

## Decisions (⚑ = deviates from an earlier decision)
1. **Room to spare** means Claude's week is at least 15 points under today's pace line. In the week's last 10%, where there is no line, it means at least 15 points are left.
2. ⚑ **While there is room, a developer ticket's attempts 1 and 2 go to the agents `[roles] last-attempt` lists,** in that order: here Sonnet, then Qwen. Lead tickets being ready doesn't stop it. Attempt 3 and the escalation stay as they are.
3. **The 5-hour window still has its say.** Past its mark (75%), at a real limit or resting after a refusal, developer tickets go to Qwen again until the window resets. With that window's "keep board order" lever on, the mark is its real limit, as for lead tickets.
4. **It turns itself on and off.** The runner asks before each attempt. Once usage is back within 15 points of the pace line, Qwen takes the next attempt. There is no lever and no new setting.
5. **The board's order doesn't change.** Lead tickets don't jump ahead of developer tickets.
6. **It says so:** the job's reason, the Queue's sentence, and a "Room to spare" plate under Claude's week.

## Alternatives turned down
- **A rush in the last hours only:** about 27 points fit in them, so a week with 50 points left would still lose half. Item 1 starts as soon as the week falls behind, and still covers the last hours.
- **Lead tickets first while there is room:** a second order beside the board's (ADR 45). With item 2 both kinds of ticket use Claude, so the order no longer changes how much is used.
- **Opus on developer tickets:** Sonnet passes 92% of its first attempts, and cost about a third of Opus on lead tickets of the same difficulty (F179).
- **Qwen and Claude at the same time** ([ADR 23](23-parallel-lanes.md), still Proposed): it would use both fully, but it needs a clone per job and a merge step. This rule is a few lines and doesn't get in its way.

## Consequences
- **An ordinary week shouldn't change.** At the readings checked this week before the meter restarted, usage was never 15 points under the line. A quiet first day or two will turn it on.
- **It can't take the week over the pace line by itself:** it stops 15 points short of it.
- **More Opus checkpoints:** Sonnet's code is checked by Opus ($0.95 on average) where Qwen's is checked by Sonnet ($0.24).
- **The graphics card rests** while Sonnet develops, and Qwen's rating gets fewer results.
- **A machine whose `last-attempt` lists no Claude agent, or where only Claude develops, sees no change.**
