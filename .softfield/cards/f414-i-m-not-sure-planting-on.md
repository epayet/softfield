# Milestone F414: A starred reply goes before every project's other replies

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f414-i-m-not-sure-planting-on-start`. Report: [`.softfield/reviews/f414-i-m-not-sure-planting-on.md`](../reviews/f414-i-m-not-sure-planting-on.md).
> Planted by the owner on 2026-12-23.

## Notes
I'm not sure planting on the fast lane really goes before any other planner queued? If I plant lots of things, I don't think the starred one goes first? Of the future starred one I guess?

## Today (read in the data and the code, 2026-12-23; times UTC)
A fast-lane plant stars its thread (ADR 62 item 2), and the star is what moves its reply. The four fast-lane plants so far, all in softfield (`owner_requests`, `work_queue`, `jobs`):

| Plant | Queued | Reply began | What went before it |
|---|---|---|---|
| F403 | 17 Dec 09:42 | 10:20 | eight travel-companion replies, none starred |
| F407 | 22 Dec 00:42 | at once | nothing |
| F412 | 22 Dec 21:07 | 23:08 | F398's fast-lane work until 23:02, then two travel-companion replies, none starred |
| F414 | 23 Dec 00:46 | 01:38 | fast-lane work on F381 and F412 (two last attempts, two reviews) |

- **Inside one project the star works.** F412 and F414 each went before the replies on F410, F59, F298 and F411, queued earlier. `dispatch.plan` sorts starred planning rows first, the oldest first among them.
- **Across projects it doesn't count.** `loop.project_round` asks each project in the owner's order for one queued job, and travel-companion comes first, so all its replies go before softfield's starred one. `loop.factory_plan` lists the same order. F333, Star the planning threads you care about, left this under Later.
- **A plant is only read between two jobs.** F414 was planted on 22 Dec at 23:13 and read at 00:46, when F412's developer attempts ended.
- **Fast-lane work goes before every reply,** starred or not (ADR 35 item 2; the owner on F386, Why did the runner start planner jobs: "The fast lane should go before everything"). Kept.

## Expected outcome
A starred reply, so a fast-lane plant's too, is the next reply the lead writes, whichever project it is in. Only the job already running and the fast lane's own work go before it.

## Done when
- With replies waiting in both projects, a starred reply in softfield goes before travel-companion's unstarred ones.
- The Queue page lists it in that place, and its Why here says it is starred.

## How to test
1. While a job runs, plant an idea in travel-companion with Ask the lead, then one in softfield with Ask the lead and Fast lane on.
2. After the runner's next pick, open `/queue`: softfield's starred reply is above travel-companion's, and it runs first.

## Decisions
- **D1. A starred pass in the round.** `project_round` asks every project for a starred reply after the fast-lane pass and before the queued-job pass; not while the owner pauses. `work_queue` gains `starred_only`, which keeps only the rows `dispatch.is_starred` names. Two projects with a starred reply go in the owner's project order; inside a project, the oldest starred first, as today.
- **D2. The Queue page shows the same order.** `factory_plan` puts starred planning rows first among the jobs of all projects, by the same `dispatch.is_starred`. Such a row's Why here reads "starred: goes before your other replies; only the fast lane goes first".
- **D3. No new ADR.** ADR 62 item 2 already promises "the next planning reply written", and ADR 30 item 6 sets no order between projects' replies. This does replace the limit in F333's D2 ("Within one project only"), for stars set by hand too.
- **Builds on:** `project_round`'s passes, `dispatch.is_starred`, F333's star. **Makes removable:** nothing.

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f414-01-starred-reply-first-in-every-project | lead | D1, D2 | |
