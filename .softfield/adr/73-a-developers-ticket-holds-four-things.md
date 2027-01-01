# ADR 73: a developer's ticket holds at most four things to do

- **Status:** Proposed
- **Date:** 2027-01-01
- **Deciders:** project owner (accepts), Claude (drafts)
- **Changes:** how tickets are written and routed (`runner/instructions/task-writing.md` and the planner's brief). No new gate.
- **Evidence:** the 393 developer tickets since 1 November 2026 that Qwen3.6 tried and whose text is kept, and the benchmark runs of Qwen4 from 30 December to 1 January.

## Context
- **The more a ticket asks for, the less often the local model finishes it.** Counting the lines under Done when that are the ticket's own (not "all gates pass" or "the listed tests pass"):
  - up to 2 lines: 139 of 156 passed (89%)
  - 3 or 4: 93 of 142 (65%)
  - 5 or 6: 35 of 70 (50%)
  - 7 or more: 6 of 25 (24%)
- **It isn't only that those tickets are harder:** at difficulty 3 alone it goes 90%, 62%, 48%, 30%.
- **Qwen4 shows the same.** f473-02 (9 lines) and f448-01 (7 lines) had nine runs on high and extra high, in pi and OpenCode, with a changed memory setting, and with four hours in place of two. Two finished: one was good work, the other left out the hardest line and said it was complete. The day before, on an older pi, each had finished once on high: f473-02 in 29 minutes, f448-01 on its second try with two or three blocking faults. So a big ticket can pass, but mostly by luck. On six older, smaller tickets it passed 6 of 6, where Qwen3.6 passed 2.
- **Sonnet doesn't mind.** With 5 lines or more it passed 76 of 77 lead tickets, at $0.73 each, and 18 of 19 last attempts, at $0.61.
- **Others see it too:** the chance of meeting every requirement falls much faster than that of meeting each one ([constraint saturation](https://arxiv.org/pdf/2608.12426), [many instructions at once](https://arxiv.org/html/2509.21051v1)).

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A developer's ticket has at most four Done when lines of its own.** The planner splits a longer one, so that each part works and can be merged alone.
2. **What can't be split goes to the lead,** which means Sonnet up to difficulty 4, as today.
3. **One line is one thing to check.** Joining two with "and" to stay under four doesn't count as splitting.
4. **It is guidance, not a gate:** the planner and the lead follow it, and nothing refuses a longer ticket. Tickets already queued stay as they are, unless the owner asks.

## Alternatives turned down
- **A four-hour limit:** the one run that used it finished without the hardest line.
- **Keeping less in memory after a summary** (pi's `keepRecentTokens` at 0): both tries were cut off, and one reread far more.
- **A pre-flight check that refuses a longer ticket:** it would stop work over a count.
- **Everything with five lines or more straight to Sonnet, unsplit:** Qwen passed 41 of those 95 for nothing.

## Consequences
- More, smaller tickets in a plan, and more merges to check.
- After about 30 real tickets on Qwen4, count again: if it passes 5 or 6 lines well, raise the number.
