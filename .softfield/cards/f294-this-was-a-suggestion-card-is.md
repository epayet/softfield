# Milestone F294: Sonnet takes Qwen's hard tickets and second tries, before Opus steps in

> **State:** done · **Area:** factory · **Origin:** review · **From:** F273 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f294-this-was-a-suggestion-card-is-start`. Report: [`.softfield/reviews/f294-this-was-a-suggestion-card-is.md`](../reviews/f294-this-was-a-suggestion-card-is.md).
> Planted by the owner on 2026-11-24.

## Notes
This was a suggestion card, is that a model capacity issue? 
Projects-page button tickets with browser tests (f124-02, f262-02, f273-02) all escalated after hours on the local model on 24 Nov: send tickets that add an htmx button with Playwright tests to the lead, or split the browser tests into their own ticket.

Is the best solution to split test and give them higher difficulty levels? 
I've been wondering how my Qwen is doing I've seen opus take over a lot. Does it currently take any ticket from any difficulty? Is there a threshold where it stops doing well? Would it actually be more efficient to use sonnet for hard tickets rather than have Qwen fail and opus take over? 
By more efficient here I'm talking about money/tokens rather than time. I don't mind slow of it can do it

## What we know (2026-11-25, metrics database, developer tickets Qwen started since 1 Nov)
- Routing today: `[roles] developer` lists only Qwen, so Qwen takes every developer ticket at any difficulty ("the floor: no cloud agent listed", 119 jobs since 15 Nov). The difficulty only steers between cloud agents. After Qwen fails twice, Opus writes a direction; after a third failure, Opus escalates.
- 203 tickets: Qwen merged 167 (82%), Opus 32, 4 open. By difficulty: 1: 20/20, 2: 51/59, 3: 61/75, 4: 19/30, 5: 10/13, 6–7: 6/6. By files: 1: 64/69, 2: 39/47, 3+: 64/87.
- Opus's help: 63 directions $42, 34 escalations $64. Per ticket: d1 $0.07, d2 $0.35, d3 $0.49, d4 $1.17, d5 $0.88. An escalated ticket first spent about 2 hours of Qwen over 3 attempts.
- Sonnet as the lead, same weeks: 69/71 passed, $0.24 (d2), $0.43 (d3), $0.41 (d4) a ticket.
- The three tickets in the note (difficulty 2–3, 3–4 files with a template): f124-02 went round on its browser tests, f262-02 stopped twice with no edit, and f273-02 built the panel as an f-string.

## What we know (2026-11-25, second read, 213 tickets, by Qwen's failed attempts)
| | Qwen, first try | second try, no help | third try, after an Opus direction | escalated to Opus |
|---|---|---|---|---|
| difficulty 1–3 (163) | 91 | 24 | 25 ($14.92 of Opus) | 20 ($45.00) |
| difficulty 4+ (50) | 24 | 5 | 6 ($4.98) | 15 ($44.64) |

Qwen's first two attempts cost nothing and recover 29 tickets after a first failure. Opus's $110 goes almost entirely to the 69 tickets that reach a third attempt: $1.59 each.

## Outcome
Qwen keeps attempts 1 and 2 on every developer ticket. Sonnet takes attempt 3, doing the work itself in the place the Opus direction had. When Claude is out, the ticket waits for it. As the last resort, when nothing else can start, Copilot writes a direction and Qwen takes attempt 3 with it. Opus writes no directions any more. Claude's spend on developer work drops by about two-thirds, and the weekly report shows how it goes. The whole flow is laid out in ADR 58, "How a developer ticket runs".

## Done when
- with `[roles] last-attempt` listing Sonnet first, a ticket whose second attempt failed (where a direction would have been queued) gets attempt 3 from Sonnet, even while lead tickets wait and the 5-hour window is over half used
- with Claude out, that ticket waits for Claude, and the line goes on with other work
- with Claude out and nothing else able to start, Copilot writes a direction and Qwen takes attempt 3 with it; with Copilot unable too, Qwen takes it with the test output alone
- Opus writes no direction, no direction repairs its ticket, and the board says the ticket waits for Sonnet's last try
- the weekly report shows the week's attempt-3s by who took them, their pass rate and their dollars

## Decisions
- **D1. Attempt 3 takes the direction's place in the queue** (ticket 01). Where `_queue_direction` (`runner/developer_job.py`) queues a `direction` row today (`needs_direction` true at the last attempt), it queues the ticket's attempt 3 instead, under a queue kind renamed from `direction` to `last-attempt` (`dispatch.DIRECTION` → `dispatch.LAST_ATTEMPT`; rows already queued as `direction` are read as `last-attempt`). When its turn comes, it parks while Claude is held, as the direction did (`claude_hold` → `Parked`). Otherwise it runs with role `last-attempt` (`route_developer`), whose first listed cloud agent the router picks under Claude's limits and pace only: `_lead_first` and the developers' 5-hour cap don't apply (ADR 58 item 3). It runs on the ticket's branch with `prompts.RETRY`. When `needs_direction` is false (only lint or translation failures), Qwen takes attempt 3 at once, as today. Builds on the direction's queue row and parking; adds no table, setting or job kind.
- **D2. Who did it.** The job's `agent`, the `merged_by` and the merged line name Sonnet, as for any routed agent (ADR 32 D4), so the weekly read comes from `jobs` alone.
- **D3. What goes** (this plan's removal, per ADR 52 item 5; ticket 03): Opus's direction in `give_direction` (its `session.call_claude`, the `claude_hold` → `Parked` raise), the Opus wording of `prompts.DIRECTION`, the ticket repair (`ticket.md`, its pre-flight and commit). What stays, for Copilot's direction: `prompts.DIRECTED`, `split_reset` and the `reset: true` line, the advice file in the ticket's logs, `State.directions` and `directions_per_task`. Past `direction` jobs stay in the database and the history pages (`factory_dashboard/queries.py`, `agents.py`, `milestones.py`).
- **D4. The last resort** (ticket 06). When the factory's plan picks nothing (`picked is None` in `runner/loop.py`, before Copilot's pre-review is tried) and a `last-attempt` row waits for Claude, the oldest one runs. Copilot writes its direction first: it builds on `pre_review` in `runner/review_job.py` (`router.stand_in(…, paced=True)` over `[roles] checkpoint-stand-in`, run through `_read_only_review`). The job's role is `direction`, its agent Copilot's, and its prompt is `prompts.DIRECTION` reworded to answer in its reply (3–8 lines, an optional `reset: true` line, no file written). The runner writes that reply to the ticket's advice file, then runs attempt 3 on Qwen with `prompts.DIRECTED`. If no stand-in may start, Qwen runs with `prompts.RETRY`. The row is finished either way.
- **D5. The pages' words** (ticket 04): the board's "waits for its direction" (F233, `waits_direction` in `factory_dashboard/board.py`) reads "waits for Sonnet's last try", and the line's `"checks→lead"` label reads "failed twice: Sonnet's last try · 3×: escalation". This is wording on an existing state, so no mock-up.
- **D6. The switch** (ADR 58 item 6) is one line of `factory.toml`, set in a terminal session once f294-01 is on main. It is not a ticket. One rule for every project.
- **D7. The record.** The two tables above go into `runner/instructions/author/known-range.md` as one F294 line (ticket 02).
- **D8. The weekly report** (ADR 58 item 7; ticket 05). The week's numbers (`week` in `factory_dashboard/reports.py`, F59) gain the attempt-3s: by who took them (Sonnet; Qwen after Copilot's direction; Qwen alone), how many passed, and their dollars with the escalations that followed. `REPORT` (f59-03) asks the read to compare them with the $1.59 per ticket before ADR 58. It waits for f59-03, A weekly report job, from F59 (Periodic review of the factory).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | sonnet-for-hard-developer-tickets (attempt 3 in the direction's place) | lead | 6 | – | D1, D2 |
| 02 | size-by-spread (the F294 line in known-range) | lead | 1 | – | D7 |
| 03 | no-more-directions (Opus's direction and the ticket repair go) | lead | 3 | 01 | D3 |
| 06 | idle-takes-the-last-try (Copilot's direction, then Qwen) | lead | 5 | 03 | D4 |
| 04 | board-without-directions (the pages' words) | developer | 1 | 01 | D5 |
| 05 | weekly-report-last-attempts | lead | 3 | 01, f59-03 | D8 |
