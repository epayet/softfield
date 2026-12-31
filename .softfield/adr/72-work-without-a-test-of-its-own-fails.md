# ADR 72: work without a test of its own fails the gates

- **Status:** Proposed
- **Date:** 2026-12-31
- **Deciders:** project owner (accepts), Claude (drafts)
- **Changes:** [ADR 07](07-spend-less-frontier.md) item 4 (new tests must fail on main's code). Keeps [ADR 61](61-a-refactor-ticket-keeps-main-s-behaviour.md)'s and [ADR 53](53-copilots-checkpoint-is-final.md)'s exceptions.
- **Evidence:** f448-01's test runs of 30 and 31 December 2026, and the merged tickets' commits.

## Context
- A developer's changed tests must fail on main's code. An attempt that changed **no** test passes that gate: it says "no test files changed" and goes on.
- An attempt cut off by the time limit is judged on what it left. Qwen4 was cut off on f448-01 three times, with the feature half right and not one of the ticket's tests written. Every gate passed each time, the last one after two hours in which it changed nothing. Two of them had a fault a reviewer called blocking, in just what the ticket's tests were to check.
- It is rare so far: 40 of the 523 tickets Qwen merged name tests and changed none, most of them moves or a project's first milestone. Longer thinking makes a cut-off attempt more likely, so it should grow.
- Others do the same on every change: [Titanium's build](https://www.github.com/tidev/titanium-sdk/blob/master/dangerfile.js) fails one that touches the source and no test, unless it is labelled as needing none. Nothing found measures how much it helps with coding agents.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **An attempt that changed no test is judged on the ticket's own `tests:`:** the same gate runs those on main's code. When they fail there, the lead wrote them first, and the gate passes. When they pass there, nothing tests the change, and the gate fails with "write the ticket's tests: none checks your change yet".
2. **The next attempt keeps the work** and is told so, as with any failed gate.
3. **Not asked of** a `refactor`, a `tests_only` or a content ticket, as today.

## Alternatives turned down
- **Only for an attempt that ran out of time:** the same gap is there for one that says it is done.
- **More time:** it was tried here. Two more hours on the same work wrote nothing.
- **Telling the developer in its prompt:** it is told already.

## Consequences
- Some work that merges today takes one more attempt, and a ticket whose change can't be tested must say so (`refactor: true`, or a test that main has already).
- It asks that a test exists, not that it is good: the checkpoint and the review still judge that.
