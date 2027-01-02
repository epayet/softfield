# ADR 73: a ticket asks for at most four things

- **Status:** Accepted (by the owner, 2027-01-02)
- **Date:** 2027-01-01
- **Deciders:** project owner (accepts), Claude (drafts)
- **Changes:** how tickets are written (`runner/instructions/task-writing.md` and the planner's brief). No new gate.
- **Evidence:** the 645 developer tickets since 1 November 2026 that Qwen3.6 tried, in seven projects, and the benchmark runs of Qwen4 from 30 December to 1 January.

## Context
- **The more a ticket asks for, the less often the local model finishes it.** Counting the lines under Done when that are the ticket's own (not "all gates pass" or "the listed tests pass"):
  - up to 2 lines: 171 of 190 passed (90%)
  - 3 or 4: 207 of 275 (75%)
  - 5 or 6: 82 of 140 (58%)
  - 7 or more: 14 of 40 (35%)
- **It isn't only that those tickets are harder:** at difficulty 3 alone it goes 91%, 73%, 59%, 45%.
- **Softfield's own tickets drop the most:** 87%, 67%, 48%, 21%, against 94%, 85%, 74%, 66% in the other projects.
- **A long ticket about one thing does better than one that holds several.** The lead read 40 of the 180 tickets with 5 lines or more, picked at random: 23 held parts that could merge alone, and Qwen passed 10 of them; 17 were one feature with its edge cases, and it passed 12. A small sample, sorted by judgement with the results in view.
- **Qwen4 shows the same.** f473-02 (9 lines) and f448-01 (7 lines) had nine runs on high and extra high, in pi and OpenCode, with a changed memory setting, and with four hours in place of two. Two finished: one was good work, the other left out the hardest line and said it was complete. The day before, on an older pi, each had finished once on high: f473-02 in 29 minutes, f448-01 on its second try with two or three blocking faults. So a big ticket can pass, but mostly by luck. On six older, smaller tickets it passed 6 of 6, where Qwen3.6 passed 2.
- **Sonnet doesn't mind.** With 5 lines or more it passed 113 of 114 lead-ticket jobs, at $0.68 each, and 34 of 35 last attempts, at $0.57.
- **Others see it too:** the chance of meeting every requirement falls much faster than that of meeting each one ([constraint saturation](https://arxiv.org/pdf/2608.12426), [many instructions at once](https://arxiv.org/html/2509.21051v1)).

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A ticket has at most four Done when lines of its own,** whoever does it. The planner splits a longer one, so that each part works and can be merged alone.
2. **Length says nothing about who does a ticket.** One that can't be split stays as long as it is, and goes to whoever would have had it anyway.
3. **One line is one thing to check.** Joining two with "and" to stay under four doesn't count as splitting.
4. **It is guidance, not a gate:** the planner and the lead follow it, and nothing refuses a longer ticket. Tickets already queued stay as they are, unless the owner asks.

## Alternatives turned down
- **A four-hour limit:** the one run that used it finished without the hardest line.
- **Keeping less in memory after a summary** (pi's `keepRecentTokens` at 0): both tries were cut off, and one reread far more.
- **A pre-flight check that refuses a longer ticket:** it would stop work over a count.
- **Everything with five lines or more straight to Sonnet, unsplit:** Qwen passed 96 of those 180 for nothing.
- **Long tickets that can't be split to the lead,** in this ADR's first drafts: the lead's share of new tickets already went from 33% in November to 46% in December, and "it can't be split" would be one more reason to grow it (owner, 2 January). Qwen also passed 12 of the 17 such tickets read.

## Consequences
- More, smaller tickets in a plan, and more merges to check. The lead's own are split too (190 of its 481 since November had 5 lines or more), which costs some Claude: Sonnet passed them at that size.
- After about 30 real tickets on Qwen4, count again: if it passes 5 or 6 lines well, raise the number.
