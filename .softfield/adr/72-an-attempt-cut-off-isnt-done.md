# ADR 72: an attempt cut off by the time limit isn't done

- **Status:** Accepted (by the owner, 2026-12-31)
- **Date:** 2026-12-31
- **Deciders:** project owner (accepts), Claude (drafts)
- **Changes:** [ADR 15](15-allowance-aware-routing.md) item 7 (what follows a timed-out attempt). Keeps [ADR 07](07-spend-less-frontier.md) item 4, [ADR 53](53-copilots-checkpoint-is-final.md) and [ADR 61](61-a-refactor-ticket-keeps-main-s-behaviour.md) as they are: no new rule about tests.
- **Evidence:** f448-01's and f473-02's test runs of 30 and 31 December 2026, the merged tickets' commits, and the 238 attempts whose logs are kept.

## Context
- The gates check that what is there works, not that the ticket is finished. An attempt that runs out of time is judged on what it left, and when every gate passes the runner merges it: nothing in `runner/developer_job.py` asks whether the attempt ended by itself.
- **On f473-02,** Qwen4 had replaced 2 of the 20 tests the ticket names when its two hours ran out. Every gate passed.
- **On f448-01,** it was cut off three times with the feature half right and none of the ticket's tests written. Every gate passed each time, the last one after two hours in which it changed nothing. Two of them had a fault a reviewer called blocking.
- It hasn't happened in real work: 22 of the 238 kept attempts were cut off, and each failed a gate. Longer thinking makes a cut-off attempt more likely.
- Others treat cut-off work as unfinished: [Anthropic's advice for long-running agents](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents) has the next session read what was done and go on, with a feature "passing" only once it is tested, and [Qodo](https://www.qodo.ai/blog/agent-timeout-architecture/) never lets a timed-out result count as the complete one.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **An attempt cut off by the time limit never passes,** whatever its gates say.
2. **The next attempt keeps the work.** When every gate passed, it is told so, and to go through the Done when line by line and finish what is missing, its tests included.

## Settled with the owner
- **No rule that every attempt must change a test** (owner, 2026-12-31: forcing tests is what stopped some HTML changes, READMEs and refactors from merging). The first draft had one. Of the 40 merged tickets that name tests and changed none, most are page text, translations, styles, READMEs, replans and moves, which it would have held up for nothing. Every attempt that showed the gap had been cut off, so item 1 covers them.

## Alternatives turned down
- **More time:** it was tried here. Two more hours on the same work wrote nothing.

## Consequences
- Work that was finished but cut off just before its last word takes one more attempt.
