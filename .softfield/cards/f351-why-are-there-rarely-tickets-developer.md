# Milestone F351: Check the difficulty scale against what tickets really took

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-14. Base: git tag `f351-why-are-there-rarely-tickets-developer-start`. Report: [`.softfield/reviews/f351-why-are-there-rarely-tickets-developer.md`](../reviews/f351-why-are-there-rarely-tickets-developer.md).
> Planted by the owner on 2026-12-03.

## Notes
why are there rarely tickets developer difficulty above 4? scale seems heavily balanced between 2 and 4, is this biased towards my current developer capacity?

## What we know (2026-12-03, metrics database, every ticket with a difficulty)
- **Developer tickets:** 730. At 1: 49; 2–4: 589 (81%); 5 and up: 91 (12%).
- **Lead tickets:** 554. 5 and up: 203 (37%), up to 10.
- **Qwen's first attempt by difficulty:** 1: 32/41 (78%), 2: 96/149 (64%), 3: 121/233 (52%), 4: 44/113 (39%), 5: 29/52 (56%), 6: 10/19 (53%), 7: 5/6. The pass rate falls up to 4, then stops falling.
- **Corrections:** 1 ticket of 1,284 carries `difficulty_corrected:` (a 4 that was a 6). `task-writing.md` asks the review to set it, but `prompts.REVIEW` never mentions it, so the review never does.
- **Qwen's coding rating today:** about 3–4 (3.08 after its last game).

## What a wrong difficulty costs (2026-12-07, jobs since 1 Nov)
- **On a developer ticket, at run time: nothing.** `[roles] developer` lists only Qwen, and attempt 3 goes to Sonnet whatever the number (F294). The number only moves Qwen's rating, which picks nobody while Qwen is the only developer. The cost of a ticket too big for Qwen is paid at writing time, by not splitting it: failed attempts, Sonnet's last try ($0.45–0.50) and Opus escalations.
- **On a lead ticket: the 4/5 line is a $2.75 choice.** ADR 32 gives Sonnet difficulty 4 and below, Opus the rest. Sonnet: 101 tickets at 1–4, every first attempt merged, $0.19–0.46 a ticket. Opus: 50 tickets at 5–7, $3.09–3.23 a ticket. A 4 scored 5 costs about $2.75 more; a 6 scored 4 puts harder work on Sonnet, whose findings run at twice Opus's (F179 D8).
- **Qwen's first attempt by files listed:** 1 file 63%, 2: 55%, 3: 50%, 4: 51%, 5 or more: 46%. A weaker signal than the difficulty (78% → 39% from 1 to 4).

## Outcome
The lead sees what its scores led to at the moment it scores. Every planner job's "Where the work stands" ends with a few lines from the last 60 days: Qwen's first-attempt rate by difficulty, and lead tickets by difficulty with who took them and their dollars each. The rubric names the 4/5 line on lead tickets as a cost, and the after-the-fact correction no review ever made is dropped from the guidance.

## Done when
- a planner job's prompt ends its "Where the work stands" block with a "How the scores played out" part of at most 6 lines, counted from the metrics database over the last 60 days
- with no merged ticket in those 60 days, that part says so in one line instead of showing empty rates
- `task-writing.md`'s Difficulty section says what the number decides (the lead ticket's agent; nothing at run time on a developer ticket), with the 4/5 cost, and no longer asks the review to set `difficulty_corrected:`

## Decisions
- **D1. Feedback goes where the score is made.** A correction after the merge changes no decision, so the plan feeds the outcomes to the planner, which writes the tickets. It builds on `planner.where_it_stands` (`runner/planner.py`) and `work_stands` (`runner/planner_job.py`), which already add the median minutes: the same path, one more part. No table, setting or job kind.
- **D2. What the part shows.** Two rows at most per kind, by difficulty band (1–2, 3, 4, 5–6, 7 and up): developer tickets as Qwen's first attempts merged / started; lead tickets as tickets, the agent that took most of them, and dollars a ticket. Jobs whose `started` is in the last 60 days, from `jobs` joined to `tickets`; the bands are fixed in code.
- **D3. What goes (ADR 52 item 5).** The sentence asking the review to set `difficulty_corrected:` (`task-writing.md`), which was never followed. The field itself stays: `task-format.md` defines it, one ticket carries it and `rating_store` reads it, and removing it changes the task format, which needs an ADR for little gain.
- **D4. The scale and the split rule stay.** Developer tickets bunch at 2–4 because the plan splits or hands to the lead whatever Qwen is likely to fail, not because the scale is short: lead tickets use the whole range.
- **D5. Sonnet's ceiling is not this card's.** Whether Sonnet should take lead tickets at 5 is F179's read (How is Sonnet doing as an…), due at 40 Sonnet tickets and now at 101.

## Tickets
The two files keep their first draft's names: a planner job can't delete or rename a file.

| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | rescore-thirty (the planner sees how its scores played out) | lead | 4 | – | D1, D2 |
| 02 | review-corrects-difficulty (the rubric says what the number decides) | lead | 1 | 01 | D3, D4 |
