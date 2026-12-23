# Milestone F407: Move the factory's Claude jobs to Opus 5.6 and Sonnet 5.6

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f407-there-s-a-new-model-for-start`. Report: [`.softfield/reviews/f407-there-s-a-new-model-for.md`](../reviews/f407-there-s-a-new-model-for.md).
> Planted by the owner on 2026-12-22.

## Notes
There's a new model for sonnet and opus, are we using them?

## Expected outcome
Claude Code keeps itself up to date without the owner: the factory updates it once a day and says nothing about it. The owner hears of two things only: a Claude agent runs on a new model, or the updates stopped working.

## Done when
- Once a day, for the whole machine, the runner runs Claude Code's own update command; a new version is one line in the console, and nothing on the desk or the phone.
- An update that fails never stops or fails a run. When none has worked for three days, one desk item says so; the next one that works clears it.
- The first time a Claude agent runs on a model it never ran on, the run's report and one phone notification say it: "claude-sonnet now runs on claude-sonnet-5-6 (was claude-sonnet-5-5)".
- `update = false` under `[claude]` in the machine's settings turns the daily update off.

## How to test
1. The day after it merges, look at the runner's console: one line saying Claude Code was updated or is up to date, once that day.
2. When the next Claude model comes out, your phone names the agent and the new model within about a day of a job using it, and you did nothing.

## Decisions
Builds on `metrics.once` (one-off steps, machine-wide), the login item's pattern (`_login_expired` in `runner/session.py`), `notify` and `jobs.model`. It adds one module (`runner/claude_update.py`), one setting (`[claude] update`) and one desk item kind (`claude-update`); no table, page or job kind. It makes nothing removable.

- **D1 The factory runs the update itself, once a day.** Claude Code's own background update exists, but its docs don't say it works in the `claude -p` jobs the factory runs, and it left this machine on 2.1.349 for six days (see Facts). The runner runs `claude update` at a pick, at most once per UTC day across every project. It follows the owner's own release channel and sets none.
- **D2 No alert for an available update.** Claude Code's versions are all 2.1.x, so the number doesn't say which one is big. What makes one big for the factory is a new model, and D4 reports that.
- **D3 Only a lasting failure reaches the desk.** One failed try (no network) is a console line; three days without one that worked opens the item.
- **D4 A new model is told once per agent and model.** "New" means no earlier job of that agent ran on it, not "different from the last job", so a job that started on the old version and ends later doesn't tell it again.
- **D5 Models stay unpinned** (`opus`, `sonnet`): agreed on the thread.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | claude-code-updates-daily | L | 4 | – | D1–D3 |
| 02 | say-when-a-model-is-new | L | 3 | – | D4 |

## Facts (lead, 2026-12-22)
- **After the owner's update (third reply, 09:45 UTC):** Opus jobs run on `claude-opus-5-6` since 09:26 UTC (5 finished planner jobs). No Sonnet job has run since the update; the last was on `claude-sonnet-5-5` at 07:08.
- **Claude Code's version per job** is in each log's `init` event (`claude_code_version`): 2.1.335 on 8 Dec, then .339, .340 (9 Dec), .341 (10 Dec), .347 and .348 (15 Dec), .349 from 16 Dec to 22 Dec 07:54, and 2.1.355 after the owner's update. So the version did move without the factory doing anything, but in jumps; whether an open terminal session or the jobs triggered it isn't known. Versions .352 to .354 came out on 17, 18 and 21 Dec ([mise's list](https://mise-versions.jdx.dev/tools/claude-code)) and didn't arrive.
- **Opus 5.6 and Sonnet 5.6 need Claude Code 2.1.354 or later** ([model docs](https://code.claude.com/docs/en/model-config)): that is why the jobs stayed on 5.5.
- **How Claude Code updates** ([setup docs](https://code.claude.com/docs/en/setup)): a native install checks at startup and periodically, installs in the background, and the new version takes effect at the next start. `claude update` applies one at once. Channel `latest` is the default; `stable` is about a week behind, and a new model can need a version it doesn't have yet. Homebrew, WinGet, apt, dnf and apk installs don't update by default. Nothing is said about `-p` jobs. How Claude Code is installed on this machine wasn't readable from a planner job.
- **The release:** Anthropic announced Claude Opus 5.6 and Sonnet 5.6 on 2026-12-21, at the same prices as 5.5 ([MacRumors](https://www.macrumors.com/2026/12/21/anthropic-claude-opus-5-6/), [Constellation Research](https://www.constellationr.com/insights/news/anthropic-launches-claude-opus-56-claude-sonnet-56), [Bloomberg](https://www.bloomberg.com/news/articles/2026-12-21/anthropic-unveils-ai-models-after-claude-restrictions-spark-criticism)). The exact API ids weren't checked on Anthropic's own page.
- **How the factory picks a Claude model:** each agent's `model` in the machine config is an alias (`opus`, `sonnet`, as in `tests/fixtures/softfield-machine.toml`), passed to Claude Code as `--model <alias>` (`runner/claude.py`, `claude_job` → `build_command`). The installed Claude Code decides which version the alias means, so a new version arrives when Claude Code updates. The factory pins nothing. The lead couldn't read `~/.config/softfield/factory.toml` from the planner job.
- **What ran:** every Claude job that recorded its model (ADR 16 item 5, `jobs.model`) is still on 5.5. The last ones were `claude-sonnet-5-5` (checkpoint, 2026-12-22 00:41 UTC) and `claude-opus-5-5` (checkpoint, 2026-12-21 23:06 UTC). This planner job ran on Opus 5.5 too. Since 2026-10-02: 1,626 Opus 5.5 jobs, 364 Sonnet 5.5 and 268 Haiku 5.5. The model changed once before: Haiku went from `claude-haiku-4-5-20251001` to `claude-haiku-5-5` on 2026-10-07, with no change to the factory.
- **Ratings and routing:** ratings belong to the agent id (`claude-opus`), not to the version (`runner/ratings.py`, `model_of` only strips the harness). So 5.6 takes over 5.5's rating and its routing, and `jobs.model` keeps the two apart for a later comparison.
- **Check at 07:31 UTC, 2026-12-22 (second reply):** still no 5.6 anywhere. Since 2026-12-21 20:58 UTC there have been 21 Opus jobs, all `claude-opus-5-5` (the last one a review at 07:15), 12 Sonnet jobs, all `claude-sonnet-5-5` (a lead ticket at 07:08), and 3 Haiku jobs, all `claude-haiku-5-5`. Both planner jobs on this thread ran on Opus 5.5: job 4154 at 00:43 recorded `claude-opus-5-5`, and job 4189, the second, reports `claude-opus-5-5` itself. Its `jobs.model` is written only when the job ends. Most likely cause: the installed Claude Code still maps `opus` and `sonnet` to 5.5. A planner job can't run `claude --version`, so this wasn't checked. Query: `SELECT agent, model, COUNT(*), MAX(started) FROM jobs WHERE agent LIKE 'claude%' AND started >= '2026-12-21' GROUP BY agent, model`.
- **Related:** F363, "todo: thinking effort used and try new model" (idea, 2026-12-06), was planted before 5.6 existed.
