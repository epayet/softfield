# ADR 72: work without a test of its own, or cut off by the time limit, isn't done

- **Status:** Proposed
- **Date:** 2026-12-31
- **Deciders:** project owner (accepts), Claude (drafts)
- **Changes:** [ADR 07](07-spend-less-frontier.md) item 4 (new tests must fail on main's code). Keeps [ADR 61](61-a-refactor-ticket-keeps-main-s-behaviour.md)'s and [ADR 53](53-copilots-checkpoint-is-final.md)'s exceptions.
- **Evidence:** f448-01's and f473-02's test runs of 30 and 31 December 2026, the merged tickets' commits, and the 238 attempts whose logs are kept.

## Context
- A developer's changed tests must fail on main's code. An attempt that changed **no** test passes that gate: it says "no test files changed" and goes on.
- An attempt cut off by the time limit is judged on what it left. Qwen4 was cut off on f448-01 three times, with the feature half right and not one of the ticket's tests written. Every gate passed each time, the last one after two hours in which it changed nothing. Two of them had a fault a reviewer called blocking, in just what the ticket's tests were to check.
- It is rare so far: 40 of the 523 tickets Qwen merged name tests and changed none, most of them moves or a project's first milestone. Longer thinking makes a cut-off attempt more likely, so it should grow.
- **Being cut off can pass too.** On f473-02, Qwen4 had replaced 2 of the 20 tests the ticket names when its two hours ran out. What was there worked, so every gate passed and the attempt counted as passed. The runner would merge it (`_finish_attempt` and `_merge` in `runner/developer_job.py` don't ask whether the attempt ended by itself). It hasn't happened in real work: 22 of the 238 kept attempts were cut off, and each failed a gate.
- Others treat cut-off work as unfinished: [Anthropic's advice for long-running agents](https://anthropic.com/engineering/effective-harnesses-for-long-running-agents) has the next session read what was done and go on, with a feature "passing" only once it is tested, and [Qodo](https://www.qodo.ai/blog/agent-timeout-architecture/) never lets a timed-out result count as the complete one.
- For missing tests, others do the same on every change: [Titanium's build](https://www.github.com/tidev/titanium-sdk/blob/master/dangerfile.js) fails one that touches the source and no test, unless it is labelled as needing none. Nothing found measures how much it helps with coding agents.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **An attempt that changed no test is judged on the ticket's own `tests:`:** the same gate runs those on main's code. When they fail there, the lead wrote them first, and the gate passes. When they pass there, nothing tests the change, and the gate fails with "write the ticket's tests: none checks your change yet".
2. ⚑ **An attempt cut off by the time limit never passes,** whatever its gates say. When they all pass, the next attempt is told so, and to go through the Done when line by line and finish what is missing.
3. **The next attempt keeps the work** and is told so, as with any failed gate.
4. **Item 1 is not asked of** a `refactor`, a `tests_only` or a content ticket, as today.

## Alternatives turned down
- **Item 1 only for an attempt that ran out of time:** the same gap is there for one that says it is done.
- **More time:** it was tried here. Two more hours on the same work wrote nothing.
- **Telling the developer in its prompt:** it is told already.

## Consequences
- Some work that merges today takes one more attempt (one cut off just before its last word, too), and a ticket whose change can't be tested must say so (`refactor: true`, or a test that main has already).
- It asks that a test exists, not that it is good: the checkpoint and the review still judge that.
