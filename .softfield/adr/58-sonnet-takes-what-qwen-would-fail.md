# ADR 58: Sonnet takes Qwen's last attempt, in place of Opus's direction

- **Status:** Accepted (by the owner, 2026-12-01)
- **Date:** 2026-11-25 (revised with the owner on 2026-11-25, 26, 27, 30 and 1 Dec)
- **Deciders:** project owner (accepts), Claude (drafts)
- **Replaces:** [ADR 12](12-junior-feedback-and-checkpoints.md) item 6 (the lead writes a direction before a developer's last attempt), with Opus's direction prompt and its ticket repair. The direction's place in the queue, and its parking while Claude is limited ([ADR 15](15-allowance-aware-routing.md) item 10, [ADR 16](16-claude-window-and-named-milestones.md) item 4), are kept for Sonnet's last attempt. The direction itself stays only as Copilot's last-resort advice (item 4), alongside its pre-review ([ADR 51](51-copilot-pre-reviews-while-claude-is-out.md)). Not changed: Qwen takes every developer ticket's first two attempts at any difficulty, tickets carry no agent beyond `developer` or `lead`, and lead tickets ([ADR 32](32-sonnet-on-easier-lead-tickets.md)), checkpoints, escalations and planning stay as they are.
- **Evidence:** F294 (owner, 2026-11-24 to 30). Metrics database, the 213 developer tickets Qwen started since 1 Nov, by how many of Qwen's attempts failed:

  | | merged by Qwen, first try | second try, no help | third try, after an Opus direction | never: Opus escalated |
  |---|---|---|---|---|
  | difficulty 1–3 (163) | 91 | 24 | 25 ($14.92 of Opus) | 20 ($45.00) |
  | difficulty 4+ (50) | 24 | 5 | 6 ($4.98) | 15 ($44.64) |

  - Qwen's first two attempts cost nothing and recover 29 tickets after a first failure: keep them (the owner, 2026-11-25).
  - Today's third attempt costs Opus twice. It reads the branch and writes advice ($0.67). Then, for 35 of the 66 tickets that had a direction, Qwen still fails and Opus does the work itself ($1.90). That's $1.59 per ticket on average.
  - Sonnet, doing the work itself on lead tickets in the same weeks: 69 of 71 passed, at $0.24–0.43 a ticket where Opus spent $1.54–2.00 at the same difficulties.
  - 30 of the 71 directions since 1 Nov were parked for Claude's limit; their tickets waited, and the line went on with other work.

## How a developer ticket runs
1. **Attempt 1: Qwen.** Passes → merged. Fails → attempt 2.
2. **Attempt 2: Qwen,** with the test output. Passes → merged. Fails → attempt 3.
3. **Attempt 3: Sonnet,** on the same branch, with the test output, doing the work itself. It takes the place in the queue the Opus direction had.
   - **Claude can start a job:** Sonnet runs it.
   - **Claude is out:** the ticket waits for Claude, as a parked direction does today, and the line goes on with other tickets.
   - **Claude is out and nothing else can start:** Copilot reads the work and writes advice (a direction), as it does a pre-review, and Qwen takes attempt 3 with it, so the line doesn't idle. If Copilot can't start either (its month's pace), Qwen takes attempt 3 with the test output alone.
   - **Both failures were only lint or translations** (today's case with no direction): Qwen takes attempt 3 at once, as today.
4. **Attempt 3 passes** → merged. The next checkpoint and the card's review read it, as every merge.
5. **Attempt 3 fails** → Opus escalates (waiting for Claude if it is out), as today.

Opus writes no direction any more. A direction is now rare: only Copilot writes one, and only at the last resort above.

## Decisions (⚑ = deviates from an earlier decision)
1. **Any developer may take any developer ticket; the runner chooses.** A ticket says `developer`, never which model. Qwen takes attempts 1 and 2 at every difficulty.
2. ⚑ **Attempt 3 is Sonnet's,** as the flow above. `[roles] last-attempt` lists Sonnet, then Qwen. If Sonnet fails, Opus escalates.
3. **Sonnet's attempt 3 starts whenever Opus's direction could have started.** Claude has two rules for developer work. Sonnet may take a developer ticket only while Claude's 5-hour window is under half used, and only when no lead ticket waits; this keeps room for the lead's own work. Lead work, like a direction, is held back only by Claude's real limit. Attempt 3 replaces a direction, so it follows the direction's rule, not the developer rule. Example: the 5-hour window is 70% used and three lead tickets wait. A Sonnet developer job couldn't start; Sonnet's attempt 3 can, just as the direction could have. Without this, attempt 3 would almost never be Sonnet's, because lead work nearly always waits.
4. **Claude out: the ticket waits, unless the line would idle** (the owner, 2026-12-01: "only the last resort"). Attempt 3 parks until Claude is back, as a direction parks today. When nothing else can start ([ADR 50](50-the-line-never-idles-for-the-pace.md)), Copilot writes a direction and Qwen takes attempt 3 with it. Copilot is the first agent `[roles] checkpoint-stand-in` lists, within its month's pace, as for a pre-review. It answers in its reply, and the runner keeps that as the direction. This goes before Copilot's pre-review, because it unblocks a ticket. With 150-odd tickets ready, it should be rare.
5. ⚑ **Opus's direction goes, and directions no longer repair tickets.** Opus's direction prompt and the ticket repair go, since a read-only Copilot can't write a ticket. A wrong ticket reaches the escalation, which can still rewrite it. The advice prompt for Qwen and the advice file stay for Copilot's direction. Past direction jobs stay in the history pages.
6. **How it is turned on: one setting, the same for every project.** The machine's settings file (`~/.config/softfield/factory.toml`) has a `[roles]` table listing which agents may take each kind of job, in order. Today it lists only Qwen for attempt 3:

   ```toml
   [roles]
   last-attempt = ["local-qwen3.6-35b-a3b"]
   ```

   Once f294-01 is on main, the lead changes that line to put Sonnet first and Qwen second:

   ```toml
   [roles]
   last-attempt = ["claude-sonnet", "local-qwen3.6-35b-a3b"]
   ```

   Every project then follows the flow above; no project overrides it. To go back, the line is set to Qwen alone again, and attempt 3 is Qwen's, as before.
7. **The weekly report watches it:** each week, the attempt-3 jobs by who took them (Sonnet; Qwen after Copilot's advice; Qwen alone), how many passed, and their dollars with any escalation that followed, against the $1.59 per ticket before.

## Alternatives turned down
- **Copilot advises Qwen's attempt 3 whenever Claude is out** (the fourth draft): it can't beat waiting for Sonnet on Claude's cost, so Copilot advises only at the last resort (item 4). Qwen with advice passed 47% of attempt-3s with Opus's advice. Copilot's advice is likely weaker, so about half or more would still go to an Opus escalation at $1.90: roughly $1.00 of Opus per ticket. Waiting for Sonnet costs about $0.50, with Opus rarely needed after. Copilot would have to lift Qwen to about 70% to break even, and it adds a job kind to keep alive. The owner had the same doubt (2026-11-30).
- **Sonnet first on difficulty 4 and up** (the first draft): Qwen merged 29 of the 50 hard tickets without escalation, at no cost.
- **Sonnet on attempt 2:** Qwen's second try recovers 29 tickets for free.
- **Qwen takes attempt 3 whenever Claude is out** (the third draft): it saves waiting, which the owner doesn't mind, at the cost of more Opus escalations.
- **Per-project settings:** one rule, reviewed in the weekly reports (the owner, 2026-11-27).
- **Mark hard tickets `agent: lead`:** it would tie a ticket to Claude; the owner wants any developer able to take it.

## Consequences
- Expected (API-equivalent dollars): the 69 attempt-3s since 1 Nov at about $0.50 each with Sonnet, plus Opus on the few Sonnet fails, against $110 then: about $70–75 saved, roughly two-thirds. It's a forecast: Sonnet starts from Qwen's failed branch, not a clean main.
- Tickets at attempt 3 wait for Claude when it is out, as they wait for a parked direction today.
- F263 (Show the lead's direction on the Overview) would show only Copilot's rare last-resort directions.
