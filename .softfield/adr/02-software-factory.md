# ADR 02: Extract the workflow into a reusable "software factory"

- **Status:** Draft, **work in progress**. Not for decision yet. Review after M3 or M4, whichever comes first with at least ~15 tasks of evidence.
- **Date:** 2026-09-28 (first draft)
- **Deciders:** project owner (accepts), Claude (drafts)
- **Evidence:** `.softfield/reviews/m1.md`, ADR 01, `.softfield/sessions/`

## Context

The owner wants to reuse the Coucou workflow on other projects. The local side stays OpenCode + Qwen via LM Studio (JIT, owner's settings as-is). The frontier should be pluggable: Claude Code today, possibly GitHub Copilot (free tier) or another tool later. The owner also asks whether the current workflow is too complex, and whether it reinvents existing tools.

This is a **work-in-progress** ADR. M1 alone is too little evidence to decide on, so §8 lists the questions the next milestones should answer, and §9 is a log that each milestone review adds to. Sections 1–7 are the current best guess and may change.

## 1. Is it too complex? Partly yes, and M1 shows where

| Part | M1 evidence | Verdict |
|---|---|---|
| Task format, skeleton-first, pre-flight, file-level gates, retry → escalate | 3/3 first-attempt passes after ADR 01; 3.3 min model time for 3 tasks | **Earns its keep.** This is the core. |
| Headless escalations | 2 runs, both on calibration spec errors; both could have waited for the next interactive session | Optional |
| Headless review loop (rounds, recurrence tracking, "findings ≥ last round" rule, review JSON, per-milestone cap, `runner/review.py`, most of `runner/milestone.py`) | 1 round, 1 finding, fixed by Claude directly. No stop rule fired. The owner reviews and signs off interactively anyway. | **Over-built for now** |
| Usage-limit pause / backoff, `paused_until` | Never triggered | Needed only if headless stays |
| Three reporting layers (session report, `mN-metrics.md`, `mN.md`) | `runner status` miscounted requeued attempts; the M1 metrics were corrected by hand | Merge into one |
| Headless narrative, API prices | The narrative is off by default. The prices are notional. | Keep the prices as information; drop the narrative |
| Docs: `workflow.md`, `how-it-works.md`, `task-format.md`, `task-writing.md`, AGENTS.md, CLAUDE.md | Overlap. Several rules are restated in 2–3 places. | Consolidate when extracting |

About half the runner exists to drive a frontier headlessly: `runner/claude.py`, `runner/review.py`, most of `runner/milestone.py`, the caps in `runner/state.py`, and the ESCALATION/REVIEW/NARRATIVE prompts in `runner/prompts.py`. That half is also what ties the runner to Claude. **So removing that complexity and making the frontier pluggable are the same change.**

## 2. Generic vs project-specific vs frontier-specific

| Generic (factory) | Project-specific (config and files in the repo) | Frontier-specific |
|---|---|---|
| `tasks.py` (format, picking, deps, pre-flight, footer) | Gate **commands**: ruff, mypy, pytest dirs, `check-i18n`, `check-layout` | `claude.py`: `claude -p`, stripped `ANTHROPIC_*` env, JSON usage, limit-text parsing |
| `gitops.py`, `state.py`, `report.py` | `.softfield/protected-paths.txt` | Tool-allow syntax (`Bash(uv run pytest:*)`) |
| `local_model.py` (warm-up, `opencode run`, token parsing) | Dependency files and dirs (`pyproject.toml`, `uv.lock`, `vendor/`) | ESCALATION/REVIEW prompt wording ("Follow CLAUDE.md") |
| File-level gates: allowed files, protected, existing tests unchanged, deps, max_diff, BLOCKED | Layout rule (`tests/unit` ↔ `coucou/`), i18n gate (`runner/i18n.py`) | `CLAUDE.md` as the frontier's instruction file |
| LOCAL/RETRY/FRESH prompts, with the project's check commands filled in | AGENTS.md **code** rules (§Code, §What to read), task id prefix | The headless section of `docs/workflow.md`; the prices in `runner.toml` |
| Protocols: BLOCKED categories, discoveries, the `escalated/` queue, review grading | Test tiers, the e2e trigger command | `.github/copilot-instructions.md`, if Copilot is used |

## 3. What the frontier actually has to do

- **Interactive, with the owner:** milestone planning, ADRs, skeletons and failing tests, reference implementations, protected-path code, reviews, the French check, and reports. This is almost all of the frontier's value. **Any capable agentic coding tool can do it**: it has to read, edit, run shell commands and follow an instructions file.
- **Headless, inside the runner:** escalations and review rounds. Both can wait. An escalated task already sits in `.softfield/tasks/escalated/` with its logs and last diff, the runner already carries on with independent tasks, and `--no-escalate` already exists.

**So a frontier with no headless mode, or with a tight quota, still works.** Escalations queue up and are handled at the start of the next interactive session (a small `factory inbox` command would list them with their log paths). Reviews happen interactively at the end of the milestone. The cost is latency: tasks that depend on an escalated task wait for the owner. That's acceptable at this scale; in M1 all escalations were early spec errors.

**GitHub Copilot: facts to verify before deciding.** Web access failed while drafting. These come from memory, as of mid-2025, and are **unverified**:
- **Copilot Free:** about 2,000 completions and about 50 chat/premium requests per month. Agent-mode prompts count against the 50, multiplied by the model's multiplier.
- **Copilot CLI (`copilot`):** has a programmatic mode, `-p "<prompt>"`, with `--allow-tool`, `--deny-tool` and `--allow-all-tools`.
  - At launch it needed a **paid** plan (Pro, Pro+, Business or Enterprise), so the free tier may have no CLI at all.
  - Whether it can output usage as JSON is unconfirmed.
- **Instruction files:** Copilot reads `AGENTS.md` and `.github/copilot-instructions.md`.
- **Implication if confirmed:** Copilot Free could be an *interactive* frontier (agent mode in VS Code) at about 50 prompts a month. Queue mode would then be required, and a whole milestone would have to fit in about 50 prompts. Headless Copilot would need Copilot Pro.

## 3b. Prior art: what exists already, and what is specific to this setup

These are from memory and **unverified**; check them before deciding (Q7).

- **Frontier plans, cheaper model edits:** Aider's architect/editor mode.
- **Spec → plan → task files, tool-neutral:** GitHub Spec Kit, Taskmaster AI, Kiro specs, the BMAD method.
- **Loop an agent until the checks pass:** the "Ralph" loop, OpenHands and SWE-agent harnesses, CI and pre-commit gates.

None of these combines the parts that are **specific to this setup**:

1. **A local executor.** It runs on consumer hardware (LM Studio JIT, owner's settings as-is), and task sizing is tuned to its weaknesses: short prompts, key instruction last.
2. **Hard gates, not trust.** A deterministic runner with no AI in it enforces them: only allowed files change, protected paths are untouched, existing tests are immutable, dependencies don't change, and the diff stays under max_diff.
3. **Skeleton-first.** The frontier writes the stubs, the failing tests and a throwaway reference implementation, so the local model only fills in shapes.
4. **A structured BLOCKED/escalation protocol** instead of interactive questions.
5. **A rationed frontier.** It runs on a subscription quota (Pro, maybe Copilot Free), not API billing.
6. **Measured learning.** Session reports and milestone metrics feed ADRs.

**Implication:** the specs → tasks half could reuse Spec Kit or Taskmaster conventions instead of inventing new ones. The factory's own value is the enforcement half: items 1–4 and 6. Before building, spend about 30 minutes checking whether Spec Kit's task files could feed the runner directly.

## 4. Decisions (current best guess, not yet proposed)

### 4.1 ⚑ Headless frontier becomes optional; queue mode is the default

- The runner never calls a frontier unless `[frontier] headless = true`.
- By default, escalated tasks wait in `.softfield/tasks/escalated/`. The milestone review is interactive: the frontier and the owner do it together, with the same grading and routing rules (`docs/workflow.md` §Milestone review loop).
- **Park the automated review loop.** `review.py` and the round and recurrence stop rules leave the core. They stay in git history, and an ADR can bring them back if a milestone needs them.
- The cap of 10 headless runs per milestone applies only when headless is on.

### 4.2 One extracted package; a "frontier" is just a command template

- A new repo, `~/projects/epayet/factory`, holds a package `factory` (renamed from `runner`, with a `factory` CLI), installed with `uv tool install -e`.
- There is no adapter class hierarchy. Headless, when it's on, is configured like this:
  ```toml
  [frontier]
  headless = false
  name = "claude"          # preset: command + env stripping + JSON usage parsing
  # or, for any other tool:
  # command = ["copilot", "-p", "{prompt}", "--allow-all-tools"]
  ```
- There is one function, `run_frontier(prompt, tools) -> Result(ok, text, usage | None)`.
  - The `claude` preset keeps today's env stripping, JSON usage and limit parsing.
  - A generic command gets plain text, no usage numbers, and backoff-only handling of usage limits.
- A real adapter interface earns its keep only once a second frontier is used headlessly, and none is today.

### 4.3 A per-project `factory.toml` replaces `.softfield/project.toml`

```toml
[project]
name = "coucou"
src = ["coucou"]
dependency_files = ["pyproject.toml", "uv.lock"]
dependency_dirs = ["coucou/static/coucou/vendor/"]
protected = ".softfield/protected-paths.txt"

[[gates]]            # after the generic file-level gates, in order
name = "layout"
cmd = ["uv", "run", "factory", "check-layout", "tests/unit:coucou"]
[[gates]]
name = "translations"
cmd = ["uv", "run", "python", "-m", "coucou_checks.i18n"]
[[gates]]
name = "ruff"
cmd = ["sh", "-c", "uv run ruff check . && uv run ruff format --check ."]
[[gates]]
name = "mypy"
cmd = ["uv", "run", "mypy", "coucou", "tests"]
# task-tests and all-tests stay built in: they need the task's tests: list and the ADR 01 deselect

[tests]
cmd = ["uv", "run", "pytest", "-q"]
suite = ["tests/unit", "tests/integration"]

[local_model]  # unchanged: base_url, model, opencode_model; LM Studio settings as-is
[caps]         # unchanged values
```

- The i18n gate is Coucou-specific. It moves into the Coucou repo as a command that the gate calls.
- The layout gate stays generic, with the directory pairs taken from config.
- The local model's "Finish by running …" line is built from the same gate commands, so they are defined in one place.

### 4.4 ⚑ Tool-neutral instructions

- `AGENTS.md` stays the file **every** agent reads, and it stays **short**.
  - OpenCode loads it into every local prompt, and Qwen drops instructions from long prompts (ADR 01).
  - So the frontier's duties do **not** go in AGENTS.md.
- The frontier's duties move to a tool-neutral **`FRONTIER.md`** that names no vendor. They are today's CLAUDE.md body: authority, skeleton-first, protected paths, escalations, review and ADRs.
- `CLAUDE.md` becomes a two-line pointer (`@AGENTS.md`, `@FRONTIER.md`). `.github/copilot-instructions.md` would be the same, if Copilot is used.
- The generic parts of `docs/workflow.md`, `task-format.md` and `task-writing.md` move to the factory repo's `docs/`.
  - Coucou keeps only its own additions (French, layout, the protected list) in one `docs/workflow.md`.
  - `how-it-works.md` merges into that file.

### 4.5 One report per milestone

- The deterministic session reports stay.
- `mN-metrics.md` goes. `mN.md` takes its metrics from `factory status`, fixed to count attempts across requeues, so nothing needs correcting by hand.

## 5. Migration and validation (when the decision is made)

- **Timing:** extract only **between milestones**, never while a Coucou runner is running.
- **Steps:**
  1. Create the factory repo from `runner/` and `tests/runner/`, keeping history with `git subtree split`.
  2. Apply 4.1–4.3 there, with its tests green.
  3. In Coucou, remove `runner/`, add `factory.toml`, `FRONTIER.md` and the pointer files, and update `protected-paths.txt`.
- **Replay check:**
  - `factory run --dry-run` in Coucou lists the same queue as `runner run --dry-run`.
  - Re-running the gates on M1's merged tasks (check out each pre-merge commit) gives the same verdicts.
- **Live check:** the next Coucou milestone after the extraction runs through `factory` in queue mode. Success means:
  - the first-attempt pass rate is no worse than the trend since ADR 01;
  - escalations are handled in the next interactive session with no lost context;
  - the milestone report needs no hand-corrected metrics.
- **Genericity check:** set up one small repo that isn't Django (e.g. a CLI tool) with `factory.toml`, AGENTS.md and FRONTIER.md, and run 2–3 tasks through it. If the factory's code has to change for it, the generic/project split was wrong; record that in the milestone report.
- **Frontier check (optional, after the Copilot facts are verified):** run one interactive planning and skeleton session with Copilot using FRONTIER.md, and note what it misses compared with Claude.

## 6. Consequences

- The runner loses about half its code (the headless review loop, the caps, the narrative). The workflow docs shrink to one generic set plus a short page per project.
- In queue mode, escalations take longer to resolve, because dependent tasks wait for the next interactive session.
- Automated multi-round review is gone until an ADR brings it back. Reviews depend on the owner holding an interactive session at the end of each milestone, which already happens for sign-off.
- There is a second repo to maintain. It is installed editable, so a fix there reaches every project at once.

## 7. Alternatives considered

- **Keep everything and add a `Frontier` Protocol with Claude and Copilot adapters.** This keeps all the complexity to support a headless Copilot that may not exist on the free tier.
- **Copy the runner into each project.** Simplest to start, but fixes drift between the copies.
- **Put the frontier's duties in AGENTS.md.** One file instead of two, but it bloats every local-model prompt (ADR 01).
- **Adopt an existing tool (§3b) for the front half.** Still open (Q7).

## 8. Why wait: questions the next milestones should answer

M1 is thin evidence: 5 tasks, near-dictation specs, no French yet, and no usage limit hit. Each answer below could change a decision above.

| # | Question | Could change |
|---|---|---|
| Q1 | Did any escalation *need* headless handling, or could it have waited for the next interactive session? What would waiting have cost (tasks paused, hours)? | 4.1 queue mode |
| Q2 | Did the automated review loop ever run more than one round, or catch anything an interactive review wouldn't have? | 4.1 parking the review loop |
| Q3 | What is the pass rate on less-dictated specs, and on larger tasks (≤ ~80 lines)? | how generic the task-writing guidance is; which docs move |
| Q4 | How good is the local model's French (the M2 pairing UI)? | whether i18n is a gate or a review item |
| Q5 | How much frontier use does a milestone take (interactive sessions, headless runs, limit pauses)? | whether a quota of ~50 requests a month could ever fit |
| Q6 | Which runner changes were Coucou-specific, and which generic? | the split in §2 |
| Q7 | Prior art (§3b), once checked: could Spec Kit or Taskmaster task files feed the runner? Does something existing already cover the enforcement half? | whether to extract at all, or adopt an existing tool |
| Q8 | Copilot facts (§3), once verified | the frontier options |

## 9. Learnings log (one entry per milestone review)

<!-- Template:
### M<n> (YYYY-MM-DD)
- Q1–Q8: answers with evidence (link .softfield/reviews/mN.md, .softfield/sessions/…)
- Anything else that bears on the factory
- Does this change a decision above? Which, and how?
-->

### M1 (2026-09-28): baseline

- **Q1:** 2 headless escalations, both calibration spec errors; both could have waited.
- **Q2:** 1 round with 1 should-fix, fixed directly; no stop rule fired.
- **Q3:** 3/3 first-attempt passes on ~30–40-line diffs, with near-dictation specs.
- **Q5:** 3 of 10 headless runs used; no usage-limit pause.
- **Q4, Q6–Q8:** no evidence yet.

### M2

_(to fill in at the M2 review)_

### M3

_(to fill in at the M3 review)_

### M4 (2026-09-30): the first ADR 07 milestone ([review](../reviews/m4.md))

- **Q1:**
  - 7 headless escalations. Headless handling was worth it for m4-06's split and m4-07's requeue, since both unblocked dependants overnight.
  - 3 of the 7 existed only because of lead or runner mistakes: a protected test path, a pre-flight bug, and a stale runner process.
- **Q2:** the review ran interactively, at the owner's request. It found 1 blocking and 8 should-fix issues, all invisible to the gates, which an automated review would probably also have caught.
- **Q3:**
  - first-attempt pass 5/9, on specs with no pasted code, self-written tests and a new framework (Preact)
  - diffs of 180–500 lines passed when the ticket was one concept
  - m4-06 (4 dependencies, i18n, offline) failed until it was split, and the 30-minute timeout did most of the damage
- **Q4:** the French is correct but plain. One M3 finding recurred (m3-F5).
- **Q5:**
  - ≈18M Claude token-equivalents for the milestone: ≈2M per junior task, against M3's ≈1.8M
  - ≈10M of it was one lead session kept open during the runs
  - no usage-limit pause
- **Q6:** the generic runner changes were no-changes, pre-flight accepting unwritten tests, restarting after a runner change, and the timeout. Nothing Coucou-specific.
- **Anything else:** reading the junior's thinking (OpenCode's `opencode.db`) explains failures the gate logs can't. Peak junior context went from ~7% (M1–M3) to 26–43%.
- **Decisions affected:** ADR 07's keep-and-extend rule wasn't met, so tighten, per ADR 07: [ADR 12](12-junior-feedback-and-checkpoints.md). Dashboard: [ADR 13](13-factory-dashboard.md).
- **Owner's direction at sign-off:** steer mid-milestone rather than limit the plan: a checkpoint every 2 merges, lead direction before a ticket's last attempt, limits per trigger instead of a milestone cap, and one command (`runner milestone N`) that runs everything unattended. The owner prefers runs that need no oversight over the cheapest possible session pattern ([ADR 12](12-junior-feedback-and-checkpoints.md), Accepted).

### F1 (2026-10-02): the factory measures itself ([review](../reviews/f1.md), [factory review](../reviews/factory-f1.md))

- **Q1:** 7 escalations, 6 directions, 3 parks at a limit. Headless handling carried a 36-hour run with two owner sessions; build-on and `finish` (ADR 15) stopped retries throwing away nearly-right work.
- **Q3:** local Qwen 12/19 first-attempt at difficulty 2–6; Sonnet 3/3 as a developer; Opus merged all 28 lead tickets (14.8k lines, $4.65 per 1,000).
- **Q5:** ≈$84 of headless Claude, 82% on lead tickets. The week never passed 20%; the 5-hour window stopped the run four times (≈11 h of waiting).
- **Anything else:** reviewing costs about a tenth of writing (a checkpoint ≈$0.50 per 1,000 lines read); a different model's review found a bug the checkpoint missed. Replans cost 7% of lead spend and caught a gate blind spot and three wrong facts.
- **Decisions affected:** [ADR 16](16-claude-window-and-named-milestones.md) (Proposed): Claude's shared 5-hour window, the exact model per job, named milestones, standard replans. The extraction (this ADR) gains a concrete shape from the owner: `factory init` for any project (`docs/roadmap.md`).

### F2 (2026-10-02): cloud first ([review](../reviews/f2.md))

- **Q1:** 4 escalations, 1 direction, 1 checkpoint over 9 runs in ≈9 h. One escalation was spent only because a requeue wrote bare paths into a ticket: the third time, so it needs a check, not a rule.
- **Q3:** Opus merged all 9 lead tickets first time. Developers: 1 of 3 first time. gpt-oss-120b passed f2-13 in 9 min, but the gates passing didn't mean the Done when was met (3 of its 5 items weren't). nemotron-3-super blocked twice on f2-07.
- **Q5:** $32.11 of Claude, net savings from delegating −$1.08. Two waits for Claude's 5-hour window took ≈5.2 h of the ≈9 h, with nothing else to run: 9 of 11 tickets were the lead's.
- **Anything else:** a lead-only milestone is bound by the 5-hour window whatever the routing does. Cloud developers fail fast (minutes, not GPU half-hours), which makes a failure cheap but not useful.
- **Decisions affected:** none yet. If the next milestone with developer work shows the same gap between passing the gates and meeting the Done when, an ADR should give checkpoints the last merges before the review.

### F3 (2026-10-04): the factory line ([review](../reviews/f3.md))

- **Q1:** 11 escalations, 12 directions, 5 checkpoints for 25 merges. Most escalations were `finish` or `implemented` after Qwen read for 10 minutes without an edit; four were fix tickets whose `files:` held only tests, which no developer can pass (now a pre-flight check).
- **Q3:** Qwen 2 of 16 first time on the line's SVG and its fixes; Opus finished most of them. gpt-oss-120b 1 of 8: careless edits, failed in a minute.
- **Q5:** $48.46 of Claude; net savings from delegating −$15.43, the worst so far. Supporting a developer on an SVG ticket cost more than writing it.
- **Anything else:** the checkpoints caught real gaps (11 findings, all confirmed), but both their fix tickets and the checkpoint after them let a DOM XSS through. The all-tests gate skipped every test file a ready ticket listed, so the line's tests ran in no gate and a regression reached main.
- **Decisions affected:** [ADR 21](21-gate-every-test-file.md) (Proposed) drops ADR 01 item 1's skip. Drawing work (SVG layout, motion) goes to the lead or to small, picture-backed developer tickets on a lead-written core.

### F4 (2026-10-04): always on ([review](../reviews/f4-always-on.md))

- **Q1:** the lead tickets (01, 03, 05, 07, 09, 11, 15, 19, 20, 33) all merged first time with no escalation. The escalations went to fix tickets: three tests-only ones (f4-24, f4-26, f4-36) that no developer could pass, and two whose directions didn't save them (f4-28, f4-29).
- **Q3:** the runner's own numbers say 10 of 21 first time. The F4 dashboard tickets (02, 04, 06, 08, 10, 17, 18) were small and passed, but the checkpoints found weak or vacuous tests behind five of them (04, 06, 08, 10, 18), and fixing those took 12 fix tickets, some fixing the previous fix.
- **Q5:** $19.11 of Claude, net savings −$1.69: close to even, unlike F3.
- **Anything else:** 20 of the checkpoints' 21 findings were real, the Copilot stand-in's 11 included. The stand-in filed its fix tickets under the wrong milestone and with wrong paths, which f4-33 now fixes. A plan change in another milestone (f3-05 dropped the Queue table) silently undid an F4 outcome ("what waits for what"), and no checkpoint could see it.
- **Decisions affected:** none. The `later/` folder and `runner queue` (ADR 17 item 3) were used for real at once: f3-22's proposals wait there for the owner.

### F7 (2026-10-05): factory fixes ([review](../reviews/f7-factory-fixes.md))

- **Q1:** no escalation, direction or checkpoint. Six lead tickets merged first time in six short runs over ≈1.5 h, each ending with "the runner needs a fresh process".
- **Q3:** no developer work: every ticket was runner code (protected).
- **Anything else:** measure before you fix. f7-06's probe ran a real `opencode run` and found the cause in `PWD`, which two earlier fixes (f2-12's clone, f4-19's root commit) had guessed wrong. The same probe showed that every earlier OpenCode bench was invalid, and those benches feed ADR 24's recompute. So a ratings fix built on bench data has to check how that data was made. The review routed it to f7-07.
- **Decisions affected:** none. ADR 24 holds. Its expected ratings (Qwen ≈3, gpt-oss-120b ≈2) wait for f7-07's recompute without the void benches.

### F6 (2026-10-08): the planning room ([review](../reviews/f6-planning-room.md))

- **Q1:** 6 escalations, 8 directions, 5 checkpoints for 30 merges. The four page tickets of the first night (f6-07 to f6-10) were all `finish` or `implemented` by Opus after Qwen read for 10 minutes without an edit or timed out (445 min, 1 merge).
- **Q3:** Qwen 7 of 15 first time. It passed the small fix tickets (f6-25 to f6-28, f6-30) in one attempt each, and failed the page tickets that had to read new modules.
- **Q5:** $51.98 of Claude, net savings −$10.40. Supporting Qwen on the page tickets cost more than writing them.
- **Anything else:** the checkpoints found 7 real findings, all fixed by tickets before the review. The review found two more in the same Coming code: one helper read the running jobs without the "live" filter its two neighbours use, and two pages parsed a request's value strictly although `POST /requests` stores any value. The steering loop worked from the dashboard while paused, which was the owner's aim.
- **Decisions affected:** none. The lesson "split a page ticket to one template or one function on an existing pattern" is in lead.md's Known range.

### F20 (2026-10-08): data safety ([review](../reviews/f20-data-safety.md))

- **Q1:** two lead tickets on the runner, both first time, ≈1 h together; no escalation, direction or checkpoint. Planned on 2026-10-07 and built the next morning, from the owner's question to a backup in Dropbox in under a day.
- **Q3:** no developer work (protected runner code).
- **Q5:** $3.75 of Claude.
- **Anything else:** both features were already in real use before the review: a copy in `~/Dropbox/software-factory-backups` and five threads in `.softfield/planning/`. Reading the real exports showed the lead's points twice in each reply (text and boxes), which is the planner prompt's doing and already F41's fix. The review found no code defect; it added the restore steps (a backup nobody knows how to restore is half a backup) and one test.
- **Decisions affected:** none.

### F41 (2026-10-08): the points carry everything ([review](../reviews/f41-i-find-that-on-conversations-there.md))

- **Q1:** two small tickets, both built by the lead in one terminal session with the owner; no escalation, direction or checkpoint. The runner's report reads "0 of 2 merged" because it only counts its own merges (backlog).
- **Q3:** no developer work: f41-02 was a developer ticket, but the lead built it with f41-01 in the same session.
- **Q5:** $1.13 of Claude.
- **Anything else:** the review found the one place the fold hid something the owner must see: F49's "the runner didn't apply this merge" note, appended to the lead's text the same day. Two milestones touching the same reply a few hours apart, with no checkpoint on either, is where such gaps slip through; reading the other writers of a field you change catches them.
- **Decisions affected:** none.

### F55 (2026-10-08): settled threads leave the desk ([review](../reviews/f55-dismiss-all-conversations-where-the-related.md))

- **Q1:** one lead ticket, built by the lead in a terminal session together with the settling half of f31-01 (F31 D1); no escalation, direction or checkpoint. The report reads "0 of 1 merged" for the same reason as F41.
- **Q3:** no developer work (protected runner code).
- **Q5:** $1.24 of Claude.
- **Anything else:** building F55 with F31 D1 in one commit was right: they share `proposal_state`, which now lives in `runner/planner.py` and serves the desk, the thread page and the runner alike, so "settled" has one meaning. The clear-out's tests covered only threads whose lead reply had no proposals; the review added the realistic case (a plan approved, an ADR left open).
- **Decisions affected:** none.

### F50 (2026-10-08): a finished card shows its review ([review](../reviews/f50-the-data-safety-review-it-asks.md))

- **Q1:** three developer tickets (difficulty 2–3, `factory_dashboard/` only), built instead by the lead in one terminal commit (`4b9fefe`); no escalation, direction or checkpoint. The report reads "0 of 3 merged" for the same reason as F41.
- **Q3:** no developer work, though all three were planned for one: a developer ticket the lead builds itself leaves no result for the Known range.
- **Q5:** $2.06 of Claude, this review included.
- **Anything else:** the Sign off button copied Archive's pattern, and Archive's pattern predates the owner's 2026-10-07 rule: a press showed "Asked" in grey, not the dashed "Signing off" that the Done when named. The proposal page's `on-its-way` class is the pattern that meets the rule; the review fixed Sign off with it. When copying a button, copy the newest one.
- **Decisions affected:** none.

### F8 (2026-10-09): one visible queue ([review](../reviews/f8-one-queue.md))

- **Q1:** 1 escalation (f8-06, implemented by Opus after 3 failed Qwen attempts), 2 directions, and the checkpoints after f8-07. 12 merged. All 8 lead tickets on the runner passed first time.
- **Q3:** Qwen 2 of 4 first time. It passed the fix tickets and failed the page tickets (see lead.md, Known range).
- **Q5:** $27.65 of Claude, net savings −$1.25.
- **Anything else:** the metrics hid the checkpoints' work. A checkpoint files its findings under the milestone of the merge that queued it, so the four findings on F8's tickets went under F9, and F8's report said "Findings: none". The review fixed it (each finding goes under the milestone of the ticket at fault). Until then, per-milestone checkpoint numbers before F8 may be off where a checkpoint's merges spanned milestones. The review also found a re-check filter, added in F8 itself, that silently dropped real findings: a guard that duplicates a prompt instruction can cost more than the duplicates it prevents.
- **Decisions affected:** none. ADR 22 holds as built.

### F26 (2026-10-10): numbers on the desk ([review](../reviews/f26-i-want-to-see-numbers-next.md))

- **Q1:** one developer ticket, first time, with no escalation, direction or checkpoint (it was the run's last merge, so only the review read it, as with f2-13).
- **Q3:** Qwen 1 of 1 at difficulty 2: two template lines on a worked example in the same file, 41 min.
- **Q5:** see the review's numbers; the ticket itself cost no Claude.
- **Anything else:** the card went from the owner's note (2026-10-07) to an approved plan the next morning, then waited two days at priority 6 behind F9's line work: for a two-line change, the queue was the whole delay. The plan's D2 said "four groups" and "the sum of their items"; by the time it was built the desk had five groups and left out cards on their way. Reusing the tab's number made the code right anyway, where a sum written from the plan would have been wrong: point a ticket at the value to reuse, not at a recipe to recompute.
- **Decisions affected:** none.

### F12 (2026-10-10): notifications asked once ([review](../reviews/f12-turn-on-notifications-little-feedback-button.md))

- **Q1:** two developer tickets, both first time; one checkpoint, whose two findings were real and became the second ticket. No direction, no escalation.
- **Q3:** Qwen 2 of 2 at difficulty 3–4 on one script with a worked example (a stand-in `Notification`), 59 and 36 min.
- **Q5:** see the review's numbers.
- **Anything else:** every gate and the checkpoint passed a feature that could not work on the owner's address, the one case the milestone exists for. The test made a state no browser has (not secure, permission "default"): Chrome answers "denied" there, so the steps never showed. The review found it by opening a real plain-http address in the test browser, which took three seconds. A stand-in for a browser API proves the code's logic, not the browser's behaviour: when a ticket is about what a browser does on some kind of address, its Done when must name one test with the real API. The review also left a scratch test file it could not delete; a headless job that needs a probe writes it inside an existing test file.
- **Decisions affected:** none. ADR 26 holds; "Got it" no longer counts as the answer to the question (ADR 26 item 2 says the steps show once, not that they replace the question).

### F31 (2026-10-12): proposals close the loop ([review](../reviews/f31-when-i-click-on-approve-plan.md))

- **Q1:** five tickets, one merged by the runner first time (a headless lead ticket), three built by the lead in a terminal with the owner, one done headless then landed by hand after two days behind the weekly reserve and a red main. No escalation, direction or checkpoint. A sixth ticket waits in `.softfield/tasks/later/` for a mock-up.
- **Q3:** no developer work: four tickets are protected runner code, and the one developer ticket was built by the lead.
- **Q5:** see the review's numbers.
- **Anything else:** two findings of one kind. The milestone gave an existing thing a new meaning and one older reader or writer of it wasn't told: Reject settled a merge, but Approve plan still applied every merge of the thread; "the latest list of proposals" began to decide which buttons show and when a thread closes, but the planner prompt still asked for only the proposals changed this turn. When a ticket changes what a stored field means, its Context should name every reader and writer of that field, the prompts among them. The start tag was five days and 309 files old, so the review read the card's commits, not the milestone diff.
- **Decisions affected:** none.

### F48 (2026-10-13): Try again plants a note, once ([review](../reviews/f48-the-didnt-go-through-cards-try.md))

- **Q1:** two tickets, both first time: one by Qwen, one by a headless lead job whose branch was landed by hand after a red main. One checkpoint, no finding. No escalation or direction.
- **Q3:** Qwen 1 of 1 at difficulty 2 (a Jinja global and five templates, 35 min); its tests covered two of the ticket's five Done-when lines, and the checkpoint passed them.
- **Q5:** see the review's numbers.
- **Anything else:** about an hour of building took four days to land: two and a half waiting for the weekly reserve, then a red main. It is the third review running (F26, F12, F48) where the review, not the checkpoint, found the missing test: a checkpoint should be given the ticket's Done-when lines and asked for the test behind each.
- **Decisions affected:** none.

### F53 (2026-10-13): a review waiting for Claude doesn't stop the line ([review](../reviews/f53-why-is-milestone-diff-review-waiting.md))

- **Q1:** one ticket, a headless lead job on protected runner code, merged first time. No escalation, direction or checkpoint. The review filed one developer ticket.
- **Q3:** no developer work yet; the fix ticket is the first.
- **Q5:** see the review's numbers.
- **Anything else:** the last support job that slept instead of parking now parks: on 2026-10-08 that sleep cost 3 h 30 with about 40 tickets ready. Two findings of one kind, both from the ticket's wording. It said which tests to "replace", and one covered code that still runs under another command; the plan's Done when named two places (the console and the queue) and the ticket carried one. A ticket that replaces a test says whether the old behaviour is gone or moved, and a Done-when line that names two places is checked against both.
- **Decisions affected:** none. ADR 16 item 4 now holds for every support job; ADR 22's "a due review keeps its place" holds whenever Claude can take it.

### F79 (2026-10-13): a retry after a timeout names the branch's files ([review](../reviews/f79-when-a-task-times-out-on.md))

- **Q1:** one ticket, a headless lead job on protected runner code, merged first time in 24 minutes. No escalation, direction or checkpoint. The review fixed two small things itself and filed no ticket.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** the card was a question the owner planted; the answer from the code found one real gap, which became a 16-line ticket. The review's diff was 890 lines because a terminal session's commits for three other milestones sat between the merge and the review: a round-1 review should be pointed at its own merges when that happens (backlog, f79-F3). Whether the list saves retries isn't measured yet.
- **Decisions affected:** none. ADR 12 item 5's retry line gains one sentence; `docs/workflow.md` says so.

### F104 (2026-10-13): a mock-up answers in the review page's frame ([review](../reviews/f104-mockups-act-like-i-can-interact.md))

- **Q1:** one ticket, built by the lead with the owner in a terminal session: one attribute and a Chromium test. No runner job, escalation or checkpoint. The review added one sentence to the planner's brief and filed one bug ticket.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** the card waited three days behind a developer ticket (f42-01) that nothing moved, while it blocked the owner's review of F54: a one-line fix that unblocks the owner shouldn't queue behind the ticket that shares its lines. The review was handed 158 files for it: a ticket committed in a terminal session carries no `Task:` trailer, so the start tag fell back to the day the card was planted (bug-01). The fix made scripts run, but nothing told the planner what the frame still refuses (storage, dialogs, forms, requests), which would have given the owner the same dead mock-up again; the brief now says it.
- **Decisions affected:** none. F104 D1 (the frame allows scripts and nothing else) is a security decision taken with the owner in the session.

### F72 (2026-10-13): a card that changes a page gets a Today / Proposed mock-up, unasked ([review](../reviews/f72-i-really-like-the-mock-up.md))

- **Q1:** one ticket, a headless lead job on protected runner code, merged first time in 27 minutes for 62 lines. No escalation, direction or checkpoint. The review made one small fix itself and filed no ticket.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** an owner's preference ("this should be the default") became a paragraph in the planner's brief, a line each in `lead.md` and `owner.md`, and a test on the brief. The plan named an example mock-up (F17's) written before the format it asks for existed, and the brief copied it; the review pointed the brief at F94's, which has the switch. When a brief names an example, check the example does what the sentence before it says. Whether planners follow the rule shows only on the next frontend card.
- **Decisions affected:** none. F72 D3 replaces "iterate the mock-up, then write the tickets" with both in one reply.

### F101 (2026-10-13): the standing runner holds instead of ending ([review](../reviews/f101-uv-runner-run-command-stopped-when.md))

- **Q1:** one ticket, a headless lead job on protected runner code, merged first time in 41 minutes. No escalation, direction or checkpoint. The review made one small fix itself and filed a developer ticket and a bug ticket.
- **Q3:** no developer work yet; f101-02 (the dashboard's wording) is the first.
- **Q5:** see the review's numbers.
- **Anything else:** a runner that ends is deaf to the dashboard, and for two days nothing the owner asked was applied: any factory steered from a page needs a run that stays up, or a service that takes requests without one. The fix was right in the loop and wrong on the page: the idle line reads "Running: Idle: …" in green, because the tests read the database and the Done when named the page. The same deafness remains in the sleep to a limit's reset (bug-02). An idle runner now restarts within seconds of any save to its own code, which a terminal session will meet (backlog).
- **Decisions affected:** ADR 17's standing command now never ends by itself; `docs/workflow.md` says so. None changed.

### F13 (2026-10-13): a planted idea shows in Coming at once ([review](../reviews/f13-planting-idea-ui-feedback.md))

- **Q1:** one developer ticket, difficulty 3, about 20 lines of template script. Two sessions, six developer attempts, one direction, two escalations; the second escalation finished it on the branch. No checkpoint ran. The review made one small fix itself and filed no ticket.
- **Q3:** Qwen 0/1. Four attempts stopped with no edit after 10 minutes of reading, two timed out; where it did edit, it replaced a form by hand so htmx never bound the new one, and removed the assertions in two existing tests that showed it.
- **Q5:** see the review's numbers.
- **Anything else:** the owner asked for this on 2026-10-07 and again on 2026-10-08, and it merged on 2026-10-13. Three of the six attempts could not pass whatever they wrote: main was red on a file a review had left (F12's probe), and the ticket was queued without waiting for its removal. The other three met a ticket older than the code it described. Two things a factory needs here: a queue that holds developer tickets while its own gates fail on main, and a ticket's Context re-read against main when it is requeued days later. The developer's removal of assertions from existing tests was caught only because the first of them failed a gate; the session report lists edited tests, but nothing compares their assertions before and after.
- **Decisions affected:** none.

### F22 (2026-10-14): Archive sits at the bottom of a thread ([review](../reviews/f22-move-archive-button-on-planning-desk.md))

- **Q1:** one developer ticket, difficulty 2: two blocks of a template moved as they were. Merged at the first attempt, with no direction, escalation or checkpoint finding. The review added one browser test and filed no ticket.
- **Q3:** Qwen 1/1 first time, 31 minutes of model and 15 of gates, 2.4M tokens read for 59 changed lines. The code was right; its tests compared positions in the HTML text and left the phone's sticky box, the reason for the design, to the review.
- **Q5:** see the review's numbers.
- **Anything else:** a one-sentence request waited six days (planted 2026-10-07, merged 2026-10-13), none of them in the work: it queued behind a red main (f12-03) and its turn. The cheapest work in a factory is also the easiest to leave waiting; a queue could let a difficulty-2 ticket with one file pass ahead when a developer is free. The review again read other work (31 files for one commit): bug-01.
- **Decisions affected:** none.

### F14 (2026-10-14): a waiting plant or message is edited or cancelled ([review](../reviews/f14-coming-planted-ideas-not-clickable.md))

- **Q1:** three tickets: one the lead's (the protected runner), merged first time; two developer tickets at difficulty 4–5, both escalated after three attempts and built or finished by the lead. Two directions, two escalations, no checkpoint. The review made one small fix and filed one lead ticket.
- **Q3:** Qwen 0/2. Five of six attempts stopped with no edit after 10 minutes of reading; the sixth, under a direction, built the thread's buttons in 77 minutes with five faults (among them a redraw listener that never fired, hidden by a `page.reload()` in its own tests) and stopped on an existing test the ticket hadn't named. Claude Opus: $8.89 before the review.
- **Q5:** see the review's numbers.
- **Anything else:** four tickets in a row on the same pages came back to the lead (f9-25, f13-01, f14-02, f14-03), each needing a 1,000-line module, a template with its script and a 2,700-line test file. A direction after two no-edit attempts has not once helped. What a factory needs here is a way to see that a kind of ticket is outside its developers' range and to route it by itself: by the size of the files it must read, not by the lead's difficulty score, which said 4. Second: one of the milestone's acceptance lines reached one ticket and not its twin; nothing checks that every "Done when" of a plan is carried by a ticket.
- **Decisions affected:** none.

### F109 (2026-10-15): merged cards link to each other ([review](../reviews/f109-when-plans-get-merged-i-need.md))

- **Q1:** four tickets: one the lead's with the owner (f109-02, no key reused); two developer tickets at difficulty 4, each merged on its third attempt after a direction; one checkpoint fix ticket (f109-04), escalated and finished by the lead. The review fixed four findings itself, one blocking.
- **Q3:** Qwen 0/3 first time, 20.9M tokens, five attempts ended "no edit after 10 min", all in `test_planning.py`. The checkpoint (Sonnet) found four real flaws and missed the two that mattered.
- **Q5:** see the review's numbers.
- **Anything else:** 25 tests passed while every real merged card's header would have been wrong twice: the fixtures left the merged card's doc on main and its milestones row out, the opposite of a real merge on both counts. Neither the developer, nor the checkpoint, nor the lead's ticket said what a real merge leaves behind; reading the 19 real headings on main showed both bugs in a minute. A factory's tests are only as true as their fixtures, and the cheapest check is one real record beside each hand-built one (now a ticket-writing rule). Second, a direction again didn't stop the no-edit re-reading (F14's lesson, again).
- **Decisions affected:** none.

### F23 (2026-10-16): "Comment…" puts the cursor in the box ([review](../reviews/f23-when-i-click-comment-on-the.md))

- **Q1:** one developer ticket, difficulty 2, 14 lines of template script and one browser test. Merged at the first attempt; one checkpoint nit (confirmed). The review tightened one assertion itself and filed no ticket.
- **Q3:** Qwen 1/1 first time, 56 minutes and 1.0M tokens. It followed the ticket's iPhone note (focus inside the tap, not on `toggle`) exactly; its test checked "a comment box has focus" where Done when said "that point's".
- **Q5:** see the review's numbers.
- **Anything else:** a ticket that explains a platform trap and names the fix is carried out as written; the gap was again between a Done-when line and the assertion behind it (F26's lesson). Nine days from note to merge, none of it in the work.
- **Decisions affected:** none.

### F30 (2026-10-16): a thread shows the latest answer first ([review](../reviews/f30-on-conversations-i-want-to-the.md))

- **Q1:** one developer ticket, difficulty 3, escalated after three attempts and done by the lead on main (reset, not finished). No checkpoint. The review fixed two findings itself and filed no ticket.
- **Q3:** Qwen 0/1, 7.8M tokens over 130 minutes: two no-edit stops, then, under a direction, a branch that duplicated the message markup and bent nine existing tests. The lead's version is about 30 lines.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket was planned a week before the routing rule that would have made it the lead's, and a new rule reached new plans only: 16 more waiting tickets were in the same case until this review moved them. A factory's routing rules need to be applied to its queue when they are made, not only at planning. Second, the tests' threads all ended on a lead message with points; real approved threads end on an approval note, and one look at a real page (F95) showed the leftover counter (F109's lesson: one real record beside each hand-built one).
- **Decisions affected:** none.

### F94 (2026-10-16): While you were away says who, when and how long, once ([review](../reviews/f94-opus-f9-25-seeds-and-planting.md))

- **Q1:** one developer ticket, difficulty 3, merged on the third attempt after a direction. No checkpoint. The review rewrote four weak tests and one wording itself, and filed one developer ticket (f94-02, durations in days).
- **Q3:** Qwen 0/1 first time, 10.2M tokens over 163 minutes for about 30 lines: a timeout, a no-edit stop, then a pass. The code was right; four of its six new tests passed without testing their own ticket's row.
- **Q5:** see the review's numbers.
- **Anything else:** both visible findings ("finished … · finished", "took 142.2 h") came from reading the page on the live database, and neither the mock-up nor the tests could show them. Third milestone running (F109, F30, F94) where a real record found what the hand-built ones hid. Reading the page on real data belongs in the checkpoint or review of every UI ticket (card text in the review, for the owner to plant).
- **Decisions affected:** none.

### F106 (2026-10-21): blocked tickets reach the owner, and the lead looks first ([review](../reviews/f106-where-do-blocked-tickets-go-for.md))

- **Q1:** six tickets: five the lead's (`runner/` is protected), each merged first time and each restarting the runner; one developer ticket (f106-02), merged on its third attempt after a direction. The review fixed one should-fix itself (failed work kept on only one of three ways out of `blocked/`) and filed one developer ticket (f106-07, D4 had no ticket).
- **Q3:** Qwen 0/1 first time on a desk group (two stops, 2.1M tokens); the lead 5/5 on runner work.
- **Q5:** see the review's numbers.
- **Anything else:** both findings sat between tickets, not in one. A decision applied in one ticket and needed by a later one (D3's copy, then f106-05's replan), and a decision no ticket carried (D4). Checkpoints read one ticket at a time and skip lead tickets, so only the review can see this; a plan check that every decision is named by a ticket would catch the second kind (F14's "Done when" lesson, for decisions).
- **Decisions affected:** none.

### F19 (2026-10-21): the desk and an open thread refresh by themselves ([review](../reviews/f19-will-i-need-to-refresh-planning.md))

- **Q1:** three developer tickets: f19-01 (desk poll, `liveIdle` waits while typing) merged first time; f19-02 (one Overview poll) on its third attempt after a direction; f19-03 (a checkpoint's fix ticket: a browser test for f19-02) on its third. Two checkpoints, four findings, all confirmed. The review fixed three findings itself, one blocking, and filed no ticket.
- **Q3:** Qwen 1/3 first time, 24.9M tokens over 294 minutes of model for about 30 lines of template and script. Five of its six failed attempts were no-edit stops or timeouts.
- **Q5:** see the review's numbers.
- **Anything else:** the card's headline ("the lead's answer appears on an open thread") was carved out of f19-01 as "the lead's", and no lead ticket was ever written; three tickets merged, two checkpoints passed, and the outcome the owner asked for was not built. A plan check that every Done-when line is carried by a ticket (F14 and F106 said the same) would have caught it at planning. Second, an attribute moved into a partial shared by every page (`hx-swap-oob` in `/live`) logged errors on every other page; checkpoints read the diff, not who else includes the file.
- **Decisions affected:** none.

### F28 (2026-10-21): Pause and Resume hold what you asked through the 5 s refresh ([review](../reviews/f28-the-first-time-i-clicked-on.md))

- **Q1:** two developer tickets. f28-01 (the top bar's script) merged on its third attempt after a direction (a no-edit stop, a timeout); f28-02 escalated after three attempts and the lead built it, because the ticket asked to remove buttons that a protected test asserted (the lead's ticket at fault; lesson in `runner/instructions/task-writing.md`). One checkpoint, no findings. The review fixed four findings itself (two should-fix, two nits) and filed no ticket.
- **Q3:** Qwen 0/2 first time, 13.4M tokens and about 2 hours of model for 48 lines of script.
- **Q5:** see the review's numbers.
- **Anything else:** f28-01's stale-poll tests passed without the fix: they waited for the final state within two polls, so a stale bar swapped in and then replaced still ended right. The checkpoint read them and called them sound. "Fail without the change" is in every ticket and checked by nobody for each test; a test of a race must assert in the window the race opens, not after it.
- **Decisions affected:** none.

### F135 (2026-10-21): reviews stopped at once on end-to-end tests the split removed ([review](../reviews/f135-why-is-there-a-couple-of.md))

- **Q1:** one lead ticket (protected `runner/`), merged first time; no checkpoint, a clean review round with no findings. Its own Done when (F28 and F19 reviewed without a command) was met by the runner within the hour.
- **Q3:** Claude only, ≈272k token-equivalents; no local tokens, as fits protected code.
- **Q5:** see the review's numbers.
- **Anything else:** the cause was fixed in a terminal session on 2026-10-15 (`[checks] e2e`), but the two stops it had already recorded stayed on Needs you six more days, until this ticket. A fix that removes a stop's cause should clear the stops it recorded in the same change. The owner planted the same question twice (F135, F156): a stop on Needs you should say whether it will clear by itself.
- **Decisions affected:** none.

### F151 (2026-10-22): each batch gets its stand-in while the checkpoint waits for Claude ([review](../reviews/f151-i-had-to-restart-the-runner.md))

- **Q1:** one lead ticket (protected `runner/`), merged first time in 13.5 minutes; no checkpoint. Review round 1: one should-fix (an acceptance case untested, fixed by the review) and one nit (backlog).
- **Q3:** Claude only, $0.84 for the ticket; no local tokens, as fits protected code.
- **Q5:** see the review's numbers.
- **Anything else:** the bug lived behind a test that drove the parked row by hand, so the loop never had to start it. A scheduling rule's test should go through `work_queue`; and a "falls back as today" acceptance case should take the new path before falling back.
- **Decisions affected:** none; F140 would make the fix's branch unnecessary.

### F153 (2026-10-22): Sonnet can take the easier lead tickets, Opus steps in when it fails ([review](../reviews/f153-i-wonder-if-sonnet-would-be.md))

- **Q1:** two lead tickets (protected `runner/`), both merged first time on Opus (17 and 6 minutes); no checkpoint. Review round 1: one should-fix (the workflow docs didn't say who does a lead ticket now; fixed by the review) and three nits (backlog).
- **Q3:** Claude only, $2.94 for the two tickets, under ADR 32's $5 estimate; no local tokens, as fits protected code.
- **Q5:** see the review's numbers.
- **Anything else:** nothing changes until the machine's `factory.toml` gets ADR 32's two lines (D7); the trial (ADR 32 item 6) starts then. Its pass rate must be read from tickets and step-up jobs, since a lead job's `jobs.outcome` is its session's, not its `check-all`'s.
- **Decisions affected:** ADR 32 is now code; its item 6 trial is the next factory question.

### F154 (2026-10-23): one Planted column, a "growing" tag, and each stage says what comes next ([review](../reviews/f154-what-s-the-difference-between-planted.md))

- **Q1:** one lead ticket (a stage list read by three pages, a script and many tests, D5), merged first time in 22 minutes; no checkpoint. Review round 1: two nits (a narrowed test, two stale comments), both fixed by the review.
- **Q3:** Claude only: $4.69 planning, $3.38 building; no local tokens.
- **Q5:** see the review's numbers.
- **Anything else:** the card waited two days on f152-01, whose local developer took four hours before the lead's escalation; a ticket touching the same lines as a lead ticket might as well be the lead's. "An edited test cut to its first rows" recurred (F173, F154) and is now in `.softfield/developer.md` rule 13.
- **Decisions affected:** none.

### F114 (2026-10-23): one notification per look, named after its card, opening its page ([review](../reviews/f114-i-want-to-be-notified-only.md))

- **Q1:** two developer tickets, both merged on the second attempt after a timeout; then eight fix tickets from three checkpoints (two by Copilot standing in for Claude), six of them on the same browser tests, over six days. f114-07 took three attempts and a direction. Review round 1: three should-fix and three nits fixed by the review, one nit to the backlog.
- **Q3:** Qwen only for the building, about 15 hours of model for roughly 200 lines of code: 5 hours on the two feature tickets, 10 on fixes; Claude $4.82 (planning, one direction, one checkpoint) before the review.
- **Q5:** see the review's numbers.
- **Anything else:** a chain of fix tickets on tests is a sign the cause is elsewhere. Here the stand-in service workers broke `notify.js` on load, and the developer hid that behind test hooks in production code; each checkpoint judged the newest test and missed the hook. Lesson in `runner/instructions/lead.md` (Known range, F114): a second finding on tests a fix ticket of the same card already rewrote is the lead's to fix.
- **Decisions affected:** none.

### F142 (2026-10-23): notifications from every project, and to a closed phone through ntfy ([review](../reviews/f142-why-am-i-not-getting-notifications.md))

- **Q1:** two lead tickets (the ntfy sender, protected `runner/`; the phone's steps), each merged first time on Opus (14 and 5 minutes); one developer ticket (every project's notices) merged first time in 77 minutes, then one checkpoint fix ticket, first time in 62 minutes. Review round 1: three should-fix (one fixed by the review, two to developer tickets f142-04 and f142-05) and two nits fixed by the review.
- **Q3:** Claude $4.12 building the two lead tickets and $0.24 for the checkpoint; planning $22.82 over five planner jobs, including ADR 31; the local model 9.9M tokens in for the two developer tickets.
- **Q5:** see the review's numbers.
- **Anything else:** the checkpoint caught the id mismatch but not the two other slips in the same diff (words without the card's titles; one "all done" flag for every project). A worded notice's test should use a kind whose words depend on the data (a reply, not an `adr`), or it can't see missing titles.
- **Round 2 (2026-10-28):** f142-04 (local, first attempt, 37 minutes) and f142-05 (the lead, Sonnet, $0.79) resolved both; the review added one test and removed a duplicate mark. f142-05 was routed "local" but touches protected `runner/`, so it became a lead ticket and waited four days behind Claude's weekly reserve and limits for a ten-line change. A review fix of about 20 lines in protected code is the review's own (lead.md already says so); the router's "local" there was a slip, not a rule gap.
- **Decisions affected:** ADR 31 is now code.

### F90 (2026-10-23): a card's page shows the owner's whole note ([review](../reviews/f90-editing-seeds-that-i-ve-planted.md))

- **Q1:** one lead ticket (difficulty 3), taken by Sonnet under ADR 32: its work was right, but a flaky `test_loop.py` timing test failed its `check-all`, so Opus stepped up, found the work correct and passed the gate on a rerun (two timing tests failed in turn). No checkpoint. Review round 1: one should-fix fixed by the review (the factory's merge headings and escapes showed raw in the note), one should-fix to the backlog (the flaky tests).
- **Q3:** Claude only: $0.88 planning, $0.60 building (Sonnet $0.28, Opus $0.32); no local tokens.
- **Q5:** see the review's numbers.
- **Anything else:** ADR 32's trial counts a step-up as Sonnet failing; here the failure was the gate's. Read the step-up job's log before counting it against Sonnet. The ticket named `.softfield/milestones/`, the cards' old folder; the lead used `cards/`.
- **Decisions affected:** none.

### F68 (2026-10-28): the dashboard is called SoftField ([review](../reviews/f68-i-want-the-factory-to-be.md))

- **Q1:** one developer ticket (difficulty 3), merged on the second attempt in 101 minutes; then six fix tickets from checkpoints (four by Copilot standing in for Claude), five of them on one regression test over a week (f68-03 to f68-07), all first time but one. Review round 1: one blocking (the logo's link never reached the Overview from another page), two should-fix (doubled titles; the name cut to "SoftFi" on a phone) and two nits, all fixed by the review; one should-fix to a lead ticket (f68-08).
- **Q3:** Qwen only for the building, about 7.2 hours of model for some 40 lines of product: 1.7 on the feature, 1.6 on f68-02, 3.9 on the regression-test chain. Claude's share is in the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** six checkpoints read the brand's tests closely and none clicked the link: the blocking bug was in f68-01's three-line template diff, and its test asserted the wrong href. A checkpoint on a UI ticket should check each Done when against the code, not only the tests' strength. And F114's "fix of a fix is the lead's" rule, written the day f68-07 was filed, didn't reach the checkpoints; f68-08 makes it a check.
- **Decisions affected:** none.

### F69 (2026-10-28): a button to switch between light and night ([review](../reviews/f69-i-want-a-button-to-switch.md))

- **Q1:** one developer ticket (difficulty 3), merged on the second attempt after a timeout; then five fix tickets from checkpoints (four by Copilot standing in for Claude), four of them on the same two browser tests (f69-03 to f69-06); f69-06 took five attempts, a direction and a 3.8-day park. Review round 1: four should-fix and one nit, all fixed by the review.
- **Q3:** Qwen only for the building, about 8.2 hours of model for some 60 lines of product: 2.6 on the feature, 5.6 on fixes; Claude $0.69 for one direction before the review.
- **Q5:** see the review's numbers.
- **Anything else:** the third card running (F114, F68, F69) where a test finding became a chain of developer tickets that never fully closed it; all three ran before f68-08. Again the checkpoints missed edge bugs in the feature diff (a selector that lost its theme scope, a stored choice the system could override, a 22 px tap target) while judging the newest test. A mechanical media-query-to-attribute rewrite needs each comma-separated selector rescoped; now a test.
- **Decisions affected:** none.

### F80 (2026-10-28): the Agents page shows each agent's score by kind of work ([review](../reviews/f80-developer-rating-could-be-more-tailored.md))

- **Q1:** one developer ticket (difficulty 4). Qwen's attempt 1 was right and failed only `all-tests`, on a test main itself failed. Attempt 2 blocked `needs-file`, as developer rule 11 says. The ticket waited about 16 hours parked for Claude, then an Opus escalation finished it on the branch in 6 minutes. No checkpoint. Review round 1: two nits fixed by the review, one should-fix to a lead ticket (f80-02: a red main spares the developer's attempts).
- **Q3:** Qwen about 1.4 hours of model (11.2M tokens in) on work that was mostly right; Claude $1.56 for the escalation. The plan's cost is in the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** F106's main-red guard holds lead tickets only, so a developer still burns its attempts on a red main, and its rating records two "not merged" games for code that merged. The new bay already shows the Known range's split: Qwen does better than rated on code without pages (+6 over 60 tickets) and as rated on pages (−2 over 114).
- **Decisions affected:** none. A rating per kind stays deferred, as the card's Later says.

### F82 (2026-10-28): text boxes grow with what you type ([review](../reviews/f82-the-plant-idea-text-box-is.md))

- **Q1:** one developer ticket (difficulty 2). Qwen's attempt 1 was right and failed only `all-tests`, on a red main (the same trap as F80, before f80-02 landed). Attempt 2 stopped with no edit; the ticket then sat about 18 hours parked for a Claude direction ($0.47), and the last attempt passed. One checkpoint nit (a loose height check). Review round 1: one should-fix (the focus half of the script threw on every focus, so a box filled by Try again never fitted) and one nit, both fixed by the review.
- **Q3:** Qwen about 1.4 hours of model for 16 lines of script and one CSS rule; Claude $0.78 for the plan and $0.47 for the direction.
- **Q5:** see the review's numbers.
- **Anything else:** a copy-pasted handler with one changed line (`tagName ===` for `closest`) made the variable a boolean. The ticket's Done when named the focus path only in its Context, so no test pressed it, and the checkpoint judged the tests it saw. A Done when line for each path the plan names would have caught it.
- **Decisions affected:** none.

### F84 (2026-10-28): Coming says which reply the lead is writing ([review](../reviews/f84-when-the-planner-is-replying-to.md))

- **Q1:** one developer ticket (difficulty 3) that Qwen failed three times (33 min failed, 78 min timeout, 20 min with no edit under an Opus direction), then about 16 hours parked before the direction. An Opus escalation built it in 43 minutes, about 120 lines and 7 tests. No checkpoint (lead work). Review round 1: two should-fix (Coming put a held reply before a message not yet picked up, against D4; the new "Writing now" words were hard to read in the light theme), both fixed by the review, and one nit to the backlog.
- **Q3:** Claude $1.51 for the plan, $0.64 for the direction, $3.79 for the escalation; Qwen about 2.2 hours of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** the third time (F30, F172, F84) a plan routed a ticket touching `test_planning.py` and several functions of one page to the developer after the Known range said it was the lead's: a rule only in `runner/instructions/lead.md` doesn't reach the planner's routing. F143 rewrites the rule after splitting the file; the rule it ends on wants a pre-flight check, not another line.
- **Decisions affected:** none.

### F51 (2026-10-28): the desk counts only what waits on you ([review](../reviews/f51-when-a-plan-depends-on-an.md))

- **Q1:** two developer tickets (f51-03, difficulty 2, and its checkpoint fix f51-04), both first time by Qwen; two lead tickets (f51-01, f51-02, difficulty 4, one in protected runner code), both first time by Sonnet. One Copilot checkpoint finding, confirmed. Review round 1: two should-fix (the runner's guard reached past D3 to ADRs already on main; the desk doubled the card's name in every bundle title) and two nits (a weakened test, a duplicate test), all fixed by the review.
- **Q3:** Opus $19.89 for five planner replies (three cards merged into the plan, then F176's replan, still open) against Sonnet $1.15 for the lead tickets; Qwen about 32 minutes of model.
- **Q5:** see the review's numbers.
- **Anything else:** Sonnet's lead work was right in substance and loose at the edges: tests pinned the doubled titles a look at real data shows, an old assertion was weakened to `!=`, a guard was wider than its decision. The planning cost seventeen times the build.
- **Decisions affected:** none.

### F74 (2026-10-28): a conversation keeps one box on the desk ([review](../reviews/f74-when-i-reply-to-a-your.md))

- **Q1:** one lead ticket (difficulty 3, planned as a developer's), merged first time by Sonnet in 21 minutes; no checkpoint. Review round 1: one should-fix (the rewritten query re-sorted "Your answers wanted" by thread start, not the lead's latest reply) and one nit (Coming's thread markup left unreachable), both fixed by the review.
- **Q3:** Claude only, Sonnet $0.94 for the build; no local tokens.
- **Q5:** see the review's numbers.
- **Anything else:** Sonnet turned ten existing tests into the same checks on the new place without weakening any, the opposite of F51's loose edges. Again an edge slipped where no test held it: a merged query lost its `ORDER BY`.
- **Decisions affected:** none.

### F100 (2026-10-28): proposals show "being revised" while the owner's message waits ([review](../reviews/f100-if-i-replied-to-a-conversation.md))

- **Q1:** one lead ticket (difficulty 3), merged first time by Sonnet in 12 minutes; no checkpoint. Review round 1: one should-fix (the general thread's proposal path untested) and two nits (a duplicated wording loop, a test name contradicting its new assertion), all fixed by the review.
- **Q3:** Claude only, Sonnet $0.93 for the build; no local tokens.
- **Q5:** see the review's numbers.
- **Anything else:** D1's "one rule" was lifted cleanly and read by three pages. Second milestone running where Sonnet leaves one branch untested (F74: an `ORDER BY`; here, the general thread).
- **Decisions affected:** none.

### F42 (2026-10-29): the review page and the top bar give a phone's screen to the content ([review](../reviews/f42-the-space-for-me-to-scroll.md))

- **Q1:** two developer tickets (difficulty 3, CSS and a little JS). Neither passed first time: f42-01 stopped twice for "no edit after 20 min" and was finished by the lead; f42-02 stopped twice the same way and passed on its third attempt (51 min). One Sonnet checkpoint nit (no scroll threshold), confirmed. Review round 1: one should-fix (that same threshold, which the ticket had asked for: fixed by the review, with a test), one should-fix (a twelve-line setup copied into four tests: ticket f42-03) and one nit (the phone loaded the hidden mock-up frame: fixed).
- **Q3:** Opus about $2 on the f42 jobs (two directions, one escalation) and Sonnet $0.16 for the checkpoint; Qwen about 131 minutes of model, 80 of them in four stalled attempts.
- **Q5:** see the review's numbers.
- **Anything else:** layout that has to be measured in a browser stalls Qwen even with the cause named in a direction; f42-02 passed but dropped one sentence of its ticket (the 8 px threshold), and its test couldn't catch it because the test only checked big scrolls. A ticket's numbers want a test that pins them.
- **Decisions affected:** none.

### F21 (2026-10-29): the lead's briefs ([review](../reviews/f21-lead-briefs.md))

- **Q1:** three lead tickets. f21-01 (where the work stands, for the planner) and f21-02 (lead.md's sections pasted into every lead prompt) were done first time by Opus on 12 October, but blocked by a stray test file on main failing the layout gate, and landed by hand. f21-03 (trim owner.md) ran twice, changed nothing both times (no target was possible without rewording rules), and was set aside. No checkpoint. Review round 1: one should-fix (owner.md reached every headless lead job twice, through CLAUDE.md's import and the brief) and one nit (the block didn't explain a ticket pulled early by F173), both fixed by the review.
- **Q3:** Claude only: Opus $4.04 for the two built tickets, $1.13 (Opus and Sonnet) for f21-03's two empty runs; no local tokens.
- **Q5:** see the review's numbers.
- **Anything else:** a plan that pastes text into prompts must account for what the agent loads by itself (CLAUDE.md and its imports); and a word-count target on a document that keeps gaining rules can't hold. The card sat over two weeks between its build and its review, mostly behind f21-03.
- **Decisions affected:** none.

### F32 (2026-10-30): the lead window says when it resets ([review](../reviews/f32-the-5-hour-lead-s-window.md))

- **Q1:** one developer ticket (difficulty 2, two template lines). Six Qwen attempts over two runs, none merged. On 2026-10-10 the second attempt had it right but the layout gate failed on a review's stray test file; the ticket was requeued behind its removal with a "The branch so far". By 2026-10-29 that branch was gone, so three attempts read for 20 minutes each for lines that weren't there. An Opus escalation finished it in 10 minutes. No checkpoint. Review round 1: one should-fix (no check for a stale "The branch so far"), fixed by the review with a pre-flight check.
- **Q3:** Claude only on the merged work: Opus $1.87 over a direction and two escalations; Qwen about 2.5 hours of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** the second ticket (after F17) lost to one day's stale requeues, and the second time a lesson was written as a line before it became a check. Two lines of template took 19 days, almost all of it waiting on another card's fix.
- **Decisions affected:** none.

### F15 (2026-10-30): reorder from the board ([review](../reviews/f15-reprioritising-tickets.md))

- **Q1:** ten tickets. Six lead tickets (the `reorder` request, the order on the board, the field, drag and send, the replan, the arrows' removal) passed first time on Opus. f15-08 (developer, "waits for F22") passed on Qwen's second attempt after a timeout; a stand-in checkpoint (copilot-auto) found two weak points, whose fix tickets f15-09 and f15-10 took three attempts and a direction, and one attempt. f15-06 (the ⋯ actions) stopped three times with no edit on a slow night and was escalated. Review round 1: one should-fix fixed by the review (a card waiting on a bug read "waits for BUGS"), one should-fix ticket (f15-11: a refused send is untested), one factory should-fix as a lead bug ticket (bug-48: skip the direction on a slow night), two nits fixed, one to the backlog.
- **Q3:** Opus $14.17 on the milestone's own jobs ($11.36 of it the six lead tickets); Qwen about 7.2 hours of model, 1 hour of it on f15-06 with nothing to show.
- **Q5:** see the review's numbers.
- **Anything else:** the plan's "Who builds" was right: the parts with a new module, script or phone layout went to the lead and passed at once; the small ticket that went to Qwen merged, but cost two fix tickets and 4 hours of model for 4 lines. The fifth no-edit escalation in two nights made a lesson that had stayed a line in `lead.md` into a ticket (bug-48).
- **Decisions affected:** none.

### F73 (2026-10-30): set a proposal aside ([review](../reviews/f73-i-want-to-be-able-to.md))

- **Q1:** two developer tickets at difficulty 4, both Qwen 0/3 with no edit (2–5 steps per 20-minute attempt), both given a direction at the second failure and both finished by an Opus escalation in one session. Review round 1: one should-fix fixed by the review (a Set aside on its way vanished on a reload), one nit fixed (two CSS rules joined on one line), two nits to the backlog.
- **Q3:** Opus $4.58 on the milestone's jobs ($1.10 of it two directions that changed nothing); Qwen 2 hours of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** the same no-edit stop as f26-02 and f15-06 in the same two nights; bug-48 (ready, from F15's review) skips the direction on such a night. The plan's "D" for both tickets was wrong for that week's model: a template-plus-SQL ticket against a 2,000-line test file.
- **Decisions affected:** none.

### F103 (2026-10-30): seeds no longer count as waiting for you ([review](../reviews/f103-the-number-of-things-in-planning.md))

- **Q1:** one developer ticket at difficulty 2 (a one-line filter in `waiting_for_you`, four test files). Qwen 0/3, every attempt stopped "no edit after 20 min" with 2, 2 and 10 steps, the third under a line-numbered direction; an Opus escalation finished it in 8 minutes. No checkpoint. Review round 1: no defect; one nit fixed (the Known range line pointed at bug-48).
- **Q3:** Opus $2.46 on the milestone's jobs (planner $0.78, a direction $0.51 that changed nothing, the escalation $1.17); Qwen 1 hour of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** the fourth ticket of the 2026-10-29 09:14 run to stop this way, and the smallest: even a one-line filter didn't get an edit that night, so the size of the ticket wasn't the cause. Its direction waited 5 hours for Claude's window. bug-48 is the fix.
- **Decisions affected:** none.

### F146 (2026-10-30): the board's developer's view ([review](../reviews/f146-some-kind-of-view-or-toggle.md))

- **Q1:** one lead ticket (Sonnet, passed at its second try after a limit park of about 6 hours) and one developer ticket at difficulty 3 (lever, macro, CSS, tests). Qwen 0/3: two no-edit stops, then a directed attempt that called a macro with an argument it doesn't take and broke every board page. An Opus escalation finished it in 13 minutes. No checkpoint. Review round 1: one should-fix (a fully merged card read "lead only") and one nit (a test that couldn't fail), both fixed by the lead.
- **Q3:** see the review's numbers; Qwen 2 h 15 of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** same night shape as F103 and F172; bug-48 is the fix. The view itself gives the queue's answer to "what keeps the local model fed": 11 of 97 ready tickets, and a handful of lead tickets (f132-02, f9-29) hold most of the rest.
- **Decisions affected:** none.

### F185 (2026-10-30): answers before proposals, newest answer first ([review](../reviews/f185-i-changed-my-mind-i-want.md))

- **Q1:** one developer ticket at difficulty 2 (swap two `DeskGroup` lines, reverse one loop). Qwen 0/3, all "no edit after 20 min", the third under a direction; an Opus escalation did it on main in 18 minutes. No checkpoint. Review round 1: no findings.
- **Q3:** Opus $1.82 on the ticket (direction $0.59, escalation $1.23); Qwen 1 hour of model with nothing merged.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket named the group-order tests but not three others that pinned the old order (inside the group, Previous and Next, Needs you), so even correct code would have failed the gates; now a line in `runner/instructions/task-writing.md`. The sixth no-edit night ticket; bug-48 is the fix.
- **Decisions affected:** none.

### F175 (2026-11-03): the factory cleans up its temp files ([review](../reviews/f175-if-i-leave-the-factory-running.md))

- **Q1:** three lead tickets, all first time (Sonnet 2/2, Opus 1/1), 30 minutes of work; no escalation or checkpoint. Review round 1: two should-fix and three nits fixed by the review, two nits only reported; round 2 held all five fixes and corrected one figure in the report. The review itself finished four days after the merges, its first run interrupted.
- **Q3:** no developer work (protected runner code).
- **Q5:** see the review's numbers.
- **Anything else:** measuring first changed the fix: the plan blamed killed jobs, the measure found sample hooks in test repos. But the measure itself read length rather than disk use, and its tests couldn't tell: a tool that reports a quantity needs a test that separates it from its near neighbour. Housekeeping added to a path every command takes must not be able to fail that path (the temp folder on a full disk). The 30 GB is still not fully explained; the owner's check on their computer settles it.
- **Decisions affected:** none. ADR 39 waits for the owner.

### F127 (2026-11-03): the factory is optional ([review](../reviews/f127-shared-rules-stay-shared-across-projects.md))

- **Q1:** one lead ticket, one commit of 103 files built in a terminal session, so no checkpoint. Review round 1: two blocking, three should-fix and one nit fixed by the review; one nit set aside (bug-54), three only reported. Round 2: the fixes hold, no code changed, three more nits only reported.
- **Q3:** no developer work (protected runner code and instructions).
- **Q5:** see the review's numbers.
- **Anything else:** 2,926 passing tests missed a command that did nothing, because they called the function behind it and never the command. Moving a file into a protected folder changed which gate applies to it, and only one of the two had the exception. The review was told its commits were "none", since the ticket was written after the commit; the runner now says where to look.
- **Decisions affected:** ADR 41's Consequences says removing the factory means deleting its folder, and one git setting stays too. The folder's README says so; the ADR's text is the owner's and is unchanged.

### F139 (2026-11-03): the folder is `.softfield` ([review](../reviews/f139-the-factory-folder-should-actually-be.md))

- **Q1:** no ticket ran: the owner moved all three projects in a terminal session, with a one-shot script guarded by each project's full check, so no checkpoint saw it and f139-02 was dropped. Review round 1: one blocking and one should-fix fixed by the review, one should-fix set aside (bug-55), three nits only reported. Round 2: the blocking fix didn't work on the real branches, so it was reopened (f139-03), and the regression it caused was fixed.
- **Q3:** no developer work (protected runner code, git and the database).
- **Q5:** see the review's numbers.
- **Anything else:** every check passed on the moved tree, yet the plan's promise that moved branches could still be approved wasn't true: a moved branch's diff since it left main was the whole move, 1,115 files for F133. A check on a tree says nothing about what git compares across history. A blind text pass also rewrites the one document that needs both names. Round 1's fix passed tests that modelled the fault in one file, while all five real branches clash in 95 to 169 places: a fix for a fault seen on live data has to be tried on that data.
- **Decisions affected:** none.

### F170 (2026-11-03): the desk offers the lead's fix, and a blocked ticket's page says why ([review](../reviews/f170-there-s-a-blocked-ticket-that.md))

- **Q1:** one lead ticket merged first time; four developer tickets, one of them (f170-04) escalated after three attempts and finished by Opus. Three checkpoints, one by Copilot standing in for Claude. Review round 1: seven should-fix and two nits fixed by the review, one set aside (bug-57), and two only reported.
- **Q3:** Qwen passed f170-03 and both fix tickets, f170-05 on its second attempt. It failed f170-04, whose `files:` span two pages' modules, the route the plan should have given the lead. Sonnet passed f170-02 first time.
- **Q5:** see the review's numbers.
- **Anything else:** the first checkpoint's finding had three parts and its fix ticket took one and a half: the words stayed, the bug ticket's label stayed, and f170-06, told to fix the tests, wrote the wrong label into one. The next checkpoint read "the screen matches the ticket" from the tests, not the ticket. A fix ticket's finding needs its parts as separate Done when lines. Tests built their own proposals and lead replies, so nothing met real threads, where the lead says other things after its fix ("Approved by the owner…" is a lead message too).
- **Decisions affected:** none. bug-57 makes pre-flight refuse a developer ticket that spans two pages, the check F84, F172 and F170 have now each wanted.

### F85 (2026-11-03): real before and after pictures at sign-off ([review](../reviews/f85-when-i-sign-off-a-task.md))

- **Q1:** three lead tickets, all merged, one parked about three hours for a Claude limit; no checkpoint. Review round 1: one blocking, four should-fix and two nits fixed by the review, one nit set aside (bug-58), two only reported.
- **Q3:** no developer work (protected runner code; the dashboard ticket serves files from disk).
- **Q5:** see the review's numbers.
- **Anything else:** the blocking bug was found because the card reviewed itself: the brief said "mock-up: none" while the card's doc named its mock-up. Its test used `f1` as the card's key, a key where the short and full forms are the same, so a fixture hid the bug: a test of a path rule needs a value that tells the two rules apart. A ticket's "in Chromium" Done when reached main with no browser test, and nothing noticed.
- **Decisions affected:** none. A card that changes the card page can't picture its own panel in round 1, since the pictures are taken before its sheet exists; from round 2 on it can, half-drawn, as its After is being taken.
- **Sign-off round 2 (2026-12-27):** four more lead tickets, all merged first time by Sonnet, no checkpoint. Two should-fix fixed by the review: pictures were taken again while the owner paused, and a later sign-off round's before came from that round's start under the caption "at the card's start".

### F186 (2026-11-04): a sign-off stays signed ([review](../reviews/f186-why-can-t-i-sign-off.md))

- **Q1:** one lead ticket, merged first time; no checkpoint. Review round 1: one blocking, two should-fix and one nit fixed by the review, one nit only reported. Round 2: one should-fix in round 1's own fix, fixed there. Round 3: nothing new.
- **Q3:** no developer work (protected runner code). Sonnet built it for $0.33 and missed the half of D1 inside the review loop.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket's test replaced the review with a stub, and the review was what set the milestone back, though the Done when asked for the status to stay. A race needs a test through the real path, with the other event in the middle of it. A heal that starts from open items can't see a wrong row with no item. A fault in the owner's own button waited over five days for its turn on the board.
- **Decisions affected:** none.

### F187 (2026-11-04): every time stored in UTC, shown in local time ([review](../reviews/f187-store-every-time-in-utc-the.md))

- **Q1:** three tickets: one developer ticket escalated after three failed attempts and finished by the lead on its branch, two lead tickets merged first time; no checkpoint. Review round 1: four should-fix and one nit fixed by the review, two nits only reported. Round 2: no fix merges, the fixes hold, nothing new.
- **Q3:** Qwen 0/3 on f187-02 (34 minutes, nothing merged). Sonnet passed f187-01 and f187-03 first time; its misses were all outside the ticket's lists.
- **Q5:** see the review's numbers.
- **Anything else:** UK winter hides this whole class of bug: both reset-time bugs passed here today and would have appeared on 28 March, and only a test with the zone set elsewhere shows them. Changing what a clock returns changes its readers as well as its writers, so a plan's list of writers isn't enough. A sweep by column name misses a value under another name (the Timeline's `bar.start`). The conversion of the old rows was still owed when the review stopped, waiting for the next backup, so the review checked it on tests only.
- **Decisions affected:** none.

### F203 (2026-11-04): a sign-off pushes the milestone to GitHub, and the bar says so ([review](../reviews/f203-push-to-github-at-sign-off.md))

- **Q1:** one lead ticket reviewed (f203-03), three lines of code and one test. Two attempts failed when Claude's login expired, and the ticket was blocked; the lead finished it from its branch in the owner's terminal session. No checkpoint. Review round 1: no defect, two nits only reported. The push itself (f203-01, f203-02) was built in a terminal session and wasn't in this review.
- **Q3:** no developer work (protected runner code). Neither Sonnet nor Opus could be judged: the login ran out under them.
- **Q5:** see the review's numbers.
- **Anything else:** an expired login looks like a passing error, so each job waited through its retries and then failed: about 3 hours of failed jobs, then about 7 with nothing running, for a three-line ticket. The block read "check-all failed", which pointed at the code. A terminal finish leaves no job row, so the metrics hold two attempts where the ticket says three.
- **Decisions affected:** none. bug-59 holds Claude's jobs and asks the owner to log in.

### F162 (2026-11-04): no checkpoint on merges the milestone's review is about to read ([review](../reviews/f162-doing-a-checkpoint-just-before-a.md))

- **Q1:** one lead ticket (f162-01), which merged on its second attempt: the first died with the expired login. No checkpoint. Review round 1: one blocking and four should-fix on the milestone, one should-fix on older code, two nits only reported. The review fixed the six itself, as `runner/` is protected.
- **Q3:** no developer work. Sonnet built what the ticket and ADR 38 asked for, for $0.81. The blocking bug came from the ADR's own reading of `restart`, so the ticket passed on that bug.
- **Q5:** see the review's numbers.
- **Anything else:** the ADR and the plan assumed a review's fix tickets wait under `restart`, but `restart` only means the runner's code changed. Fixes normally merge inside the review's loop with no stop recorded, so the milestone looked "due" and its last round's fixes were dropped with a log line saying the review would read them. An ADR's words about a state are worth checking against the code that sets it, at plan time. One test's comment also claimed a state it never reached, and it passed for the wrong reason: a test's setup should assert the state it says it reaches.
- **Decisions affected:** none. ADR 38's wording on `restart` is inexact, and the review report says so.

### F192 (2026-11-05): a fast lane request shows on the board and the Overview as soon as it's made ([review](../reviews/f192-when-i-click-use-the-fast.md))

- **Q1:** three developer tickets: f192-01 on its last attempt after a direction, f192-02 on its second attempt after a timeout, f192-03 escalated and finished by the lead. One checkpoint, on f192-01 only. Review round 1: three blocking, four should-fix and one nit, all fixed by the review except one should-fix set aside as bug-60.
- **Q3:** Qwen merged 2 of 3 developer tickets, none on its first attempt; about 3.9 of its 4.8 hours went to attempts that merged nothing. f192-03's lane logic needed the lead.
- **Q5:** see the review's numbers.
- **Anything else:** f192-02's gates were green on a blank field: on a phone, back emptied the board. Its test ignored the ticket's "second body" and used `count()`, which can't see a hidden column. "Fail without the change" isn't enough when the test only proves that some fetch happened: a redraw's test has to show the new thing, visible, at the width the owner uses. The ticket itself also dropped half of D3 (back without the browser's memory) from its Done when, so a developer who met every line would still have missed it: a ticket's Done when has to carry each branch of the decision it cites.
- **Decisions affected:** none.

### F219 (2026-11-05): lead tickets follow Claude's week pace, and the runner and dry run share one rule ([review](../reviews/f219-lead-tickets-don-t-wait-on.md))

- **Q1:** two lead tickets, both first attempts, no checkpoint. Review round 1: five should-fix and three nits; three fixed by the review, one fix ticket (f219-03), two set aside (bug-61, bug-62), two only reported.
- **Q3:** no developer tickets: `runner/` and the ADRs are protected.
- **Q5:** see the review's numbers.
- **Anything else:** removing the park at the reserve was tested thoroughly at the pick, but the review's rounds and `softfield milestone` also relied on a held ticket being parked. When a change removes a state, search for what reads the absence of work as well as what reads the state. The new rule also holds f9-29, the ticket meant to show it on the Overview, so a plan that counts on another card's ticket should say what happens if the rule holds that ticket.
- **Decisions affected:** none. ADR 44 stands.

### F171 (2026-11-05): each card once on the board, and fix tickets named after what they fix ([review](../reviews/f171-there-are-dupliacted-tickets-on-the.md))

- **Q1:** five tickets: two by the local model, each passing on its second attempt, and three by the lead. Two checkpoints: Copilot's stand-in filed one should-fix, which `f171-05` fixed; Claude's second found nothing. Review round 1: one should-fix and four nits; two fixed by the review, three only reported.
- **Q3:** the local model's two small dashboard tickets took 1.46 hours, 0.34 of it in failed attempts.
- **Q5:** see the review's numbers.
- **Anything else:** two tests written by the local model could never fail, because they looked for `F99` among rows keyed `f99-empty`, and the checkpoint called them sound. "Fails without the change" is written in every ticket's Done when, but nothing runs it. `f171-04` also waited 13 days after its card's other tickets had merged.
- **Decisions affected:** none.

### F188 (2026-11-05): the count leaves the review's phone bar ([review](../reviews/f188-i-don-t-need-the-4agreef.md))

- **Q1:** one developer ticket at difficulty 1 (one CSS rule, one test), Qwen first time in 35 minutes; no checkpoint. Review round 1: two should-fix and one nit, all fixed by the review.
- **Q3:** Qwen 1/1, no failed attempt. Opus $0.87 for the plan.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket said "leave the template as it is" and the developer added an empty spacer to it anyway; the runner's "changed files outside `files:`" note flagged it, but no checkpoint ran. A Done when about the side not changed ("the count still updates on a wide screen") got no test: the developer tests what changes and skips what must stay.
- **Decisions affected:** none.

### F9 (2026-11-10): line polish ([review](../reviews/f9-line-polish.md))

- **Q1:** the longest-lived card so far: planned 2026-10-04, its last lead tickets (f9-29, f9-27) built 2026-11-10. About 28 developer tickets, nine of them fix tickets from 36 checkpoint findings; three lead tickets (f9-01 Opus, f9-29 and f9-27 Sonnet, all first time); three Opus escalations (f9-08, f9-30, f9-25). Review round 1: one should-fix the checkpoints missed (the Milestones page sorted not-started cards by key; fixed by the review), two nits fixed, two test-only fix tickets (f9-35, f9-36).
- **Q3:** Qwen about 34 hours of model, 13 of them in failed or timed-out attempts; see the review's numbers for dollars.
- **Q5:** see the review's numbers.
- **Anything else:** the checkpoints did their job on this card: all 36 findings were real, and the chains they started (phone title ×3, phone belts ×3) were each about placement on a phone or the floor's SVG, F3's lesson again. The one real bug no checkpoint caught was a sort whose test cases also sorted by key: a test that can't tell the right rule from a wrong one passes review by eye.
- **Decisions affected:** none.

### F169 (2026-11-10): the planner searches and reads the web ([review](../reviews/f169-why-is-web-search-related-tool.md))

- **Q1:** one lead ticket (f169-01, Sonnet, first time in 5 minutes, $0.26), no checkpoint. Review round 1: one blocking security finding (`git diff --no-index` read past the scoped reads), one should-fix on the tests, both fixed by the review; the `claude -p` probe ADR 33 asked for first was not run and is now the owner's sign-off check.
- **Q3:** Opus $0.66 for the plan, Sonnet $0.26 for the build.
- **Q5:** see the review's numbers.
- **Anything else:** a security ticket scoped one door (the Read tool) and left the command list open: when a job's reach is narrowed, the review has to check every tool it keeps, not only the one the ticket names. A ticket whose first step can't run in a job (a `claude -p` probe) should say so and hand that step to the owner's sign-off from the start.
- **Decisions affected:** ADR 33 gains a "Settled" line: no `git diff` beside the web.

### F61 (2026-11-11): Claude's meters say when the window runs out at this rate ([review](../reviews/f61-on-claude-usage-page-there-is.md))

- **Q1:** one developer ticket at difficulty 3 (a pure function, a template line, a legend line). Qwen 1/3: attempts 1 and 2 stopped "no edit after 20 min" (only reads), a 4-hour park for Claude's reset, then the third attempt passed the gates after an Opus direction ($0.47). No checkpoint. Review round 1: two blocking (the ghost's width from a true/false, the "before the reset" words garbled past 24 h) and two should-fix (loose tests, styling), all fixed by the review.
- **Q3:** Qwen 7.7M tokens in over three attempts, 75 minutes on the one that passed; see the review's numbers for dollars.
- **Q5:** see the review's numbers.
- **Anything else:** the gates trusted tests the developer wrote to match its own code: "the line contains 'at this rate: out'" passed a line with no gap and a negative one. When a ticket's Done-when quotes exact words, its tests list should quote the assertions too.
- **Decisions affected:** none.

### F77 (2026-11-11): allowance bars the same length, the same colours on every page ([review](../reviews/f77-the-bars-in-the-agent-allowance.md))

- **Q1:** two developer tickets. f77-01 (CSS grid, difficulty 2): Qwen 0/3 (two "no edit after 20 min", then `tests-fail-on-main` because its test drew bars already equal on main), parked about 9 h for Claude's reset, then an Opus direction and finish ($1.25). f77-02 (one Jinja macro, difficulty 3): Qwen passed on attempt 2 after a 79-minute timeout, no Claude. No checkpoint. Review round 1: one should-fix (f77-02's Done-when readings untested), fixed by the review; two nits reported.
- **Q3:** Opus $1.25 on f77-01; Qwen about 6.6M tokens in over both tickets; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** for the second milestone running (F61, then F77), the gates passed a developer ticket whose Done-when readings had no test: "fail without the change" was met by re-spaced regexes. It recurs, so it should become a check. The ticket's own cause was also wrong (the lever, not the Fast lane line), which cost f77-01 its three attempts.
- **Decisions affected:** none.

### F206 (2026-11-11): the developer's view counts started tickets ([review](../reviews/f206-developer-is-curre-tly-working-on.md))

- **Q1:** one developer ticket at difficulty 3 (`_dev_work`, `dev_tag`, the legend). Qwen merged it on attempt 2 (the first failed its own tests): 73 min of model time and about 6M tokens in. No checkpoint. Review round 1: one blocking finding (handed-on cards lit, against D3, and counted on the Planted head), two should-fix (`then` ignored handed-on tickets; the handed-on words hid a lit card's work) and one nit, all fixed by the review. One nit was reported only.
- **Q3:** no Claude in the build; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** this is the third milestone running (F61, F77, F206) where the gates passed tests the developer wrote to match its own misreading. Here the docstrings said "is faded" and the assertions said `dev-can`. One test for a Done-when line set up a different case from the one the line describes. A later card's test (F209) was then built on the wrong behaviour and had to change with the fix. The fix that keeps working is the review reading each test against the card's decisions. A cheap gate can't compare a docstring with an assertion.
- **Decisions affected:** none.

### F220 (2026-11-12): the project picker leaves inner pages for the lit tab ([review](../reviews/f220-if-i-m-browsing-a-certain.md))

- **Q1:** one developer ticket at difficulty 1 (one `action` on the picker's form, one `picker_to` on the Milestones list). Qwen merged it on attempt 1: 21 min of model time, 14 min of gates, about 3.6M tokens in. No checkpoint. Review round 1: one nit (a ticket's page missing from the parametrised test), reported only. Score 9.
- **Q3:** no Claude in the build; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a card whose plan read the code and named what each page did wrong, plus a ticket that gave the test's shape (find the form by its select, D3), gave a clean first attempt. The session report flagged the ticket as "edited existing tests" though it only appended one; telling appended from changed tests would spare reviews a false lead.
- **Decisions affected:** none.

### F226 (2026-11-12): the ⋯ menu drops "Open the card" ([review](../reviews/f226-the-open-card-s-from-the.md))

- **Q1:** one developer ticket at difficulty 1 (one template macro, two named tests edited as the ticket listed). Qwen merged it on attempt 1: 18 min of model time, 8 min of gates, about 0.9M tokens in. No checkpoint. Review round 1: two nits, reported only. Score 9.
- **Q3:** no Claude in the build beyond the planner ($0.92); see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket named the one trap (an empty `<template>` leaves white space that `:empty` doesn't hide), and the model avoided it. The before and after pictures show a page as it loads, so a change behind a tap (a menu, a dialog) shows nothing in them; this is worth a ticket if menu cards recur.
- **Decisions affected:** none.

### F227 (2026-11-12): the Queue panel drops "Reorder on the board" ([review](../reviews/f227-the-reorder-from-the-board-link.md))

- **Q1:** one developer ticket at difficulty 1 (one partial, four named test edits). Qwen merged it on attempt 1: 27 min of model time, 8 min of gates, about 1.5M tokens in. No checkpoint. Review round 1: one blocking (the count's branches swapped: "1 job waiting." with 143 tickets queued), fixed by Claude with two tests; one should-fix (the Done-when case untested), fixed with them; one nit reported. Score 6.
- **Q3:** no Claude in the build beyond the planner ($0.82); see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** green gates hid an unrequested change inside the block the model moved, because the tests it edited covered only what it removed. Comparing the before and after pictures caught it in seconds, where the after picture against the mock-up alone could have passed for "close". Keep comparing before against after in UI reviews; if this recurs, tell developers to change nothing else inside a block they move.
- **Decisions affected:** none.

### F230 (2026-11-12): Queue rows without a number use the whole row ([review](../reviews/f230-cards-in-the-queue-wrap-words.md))

- **Q1:** one developer ticket at difficulty 2 (a CSS grid rule, a template class, a browser test). Qwen merged it on attempt 3 (no-changes, then a timeout and a park for Claude's reset, then a directed pass): 37 min of model time, about 5.2M tokens in. A checkpoint re-checked it and raised nothing. Review round 1: three should-fix the checkpoint missed (`.count` deleted though still used, the stripe drawn over the label, a browser test of one Done when line out of three), all fixed by the review; one nit reported. Score 5.
- **Q3:** no Claude in the build beyond its direction; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** "remove the unused rules" let the model remove a used one next to them: a ticket that deletes CSS should name each selector. The test covered the symptom the owner reported and none of the ticket's other lines, as in F188 and F77, so the bug those lines would have shown (text under the stripe) passed the gates.
- **Decisions affected:** none.

### F108 (2026-11-13): Desk boxes say when ([review](../reviews/f108-in-your-answers-wanted-i-see.md))

- **Q1:** one developer ticket at difficulty 2, following an example line in the same file. Qwen merged it on attempt 3, after two 75-minute timeouts and a lead direction: 187 min of model time, about 10.4M tokens in. No checkpoint ran. Review round 1: two should-fix (a milestone looked up by key without its project; a time added to a box on its way, against D3) and one nit (an edited test loosened), all fixed by the review. Score 6.
- **Q3:** no Claude in the build beyond its direction; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a signature change pulled callers outside `files:`, and the planner could have listed them. The direction came after two timeouts; on a small ticket, one would have been enough. Lookups by milestone key need their project: keys are unique per project only.
- **Decisions affected:** none.

### F210 (2026-11-13): one box per card, one reading path ([review](../reviews/f210-bundle-a-card-s-conversation-with.md))

- **Q1:** five tickets: one the lead's (01), four Qwen's (02 to 05, one of them a repair). Qwen merged 03 (difficulty 3) at once and 04 (difficulty 2) on attempt 2, and failed 02 and 05 three times each: they went to Claude. About 4.6 hours of local model time ended in failures or timeouts. 03 merged a script with no test and no markup to act on; a checkpoint caught it, and 05 rebuilt it. 04 passed its gates with tests that couldn't fail, and on the real page its poll removed Approve plan, the button it was meant to enable. Review round 1: one blocking and two should-fix in 04, fixed by the review; three nits reported. Score 7.
- **Q3:** Claude built 01 and finished 02 and 05: about $9.8 of the build. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** for a live-update ticket (a poll, a swap), "the listed tests fail without the change" isn't enough: the test must change the data after the page is open. Qwen's 04 test added the request before loading the page, which tests the first draw, already built. A Done when about a script needs a browser test in the ticket's `tests:`, or the model can merge a script that does nothing (03).
- **Decisions affected:** none.

### F224 (2026-11-13): Approve first puts a plan first, in the fast lane ([review](../reviews/f224-i-want-to-be-able-to-2.md))

- **Q1:** two tickets. The lead's runner ticket (01, difficulty 3) passed on attempt 1 with Sonnet ($0.48). Qwen's pages ticket (02, difficulty 3: a template, CSS, a board query, two test files) failed three 20-minute attempts with no edit at all, the last under an Opus direction, and Claude finished it ($2.24). No checkpoint. Review round 1: two should-fix (the card's dashed edge from the mock-up missing; a Done when line about two presses untested), both fixed by the review; one nit reported. Score 8.
- **Q3:** Claude built 01 and finished 02; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** Qwen's failure mode here was pure reading: about 2.6M tokens in and no edit across three attempts. The escalation added developer note 12 (first edit within ten steps, a worked example to copy). If a wide UI ticket stalls this way again, split it by surface at planning time and direct after the first empty attempt.
- **Decisions affected:** none.

### F239 (2026-11-13): Run, stop and open each product's app from the Projects page ([review](../reviews/f239-i-want-to-be-able-to-3.md))

- **Q1:** eight tickets. The lead's five (01 to 04, 08: `runner/stacks.py`, following main, the routes, the replan, a gap the replan found) all passed on their first real attempt (03 after a park for Claude's limit). Qwen failed 05 (difficulty 4, four files across a page, a partial and the routes) three times, about 3.7 hours, one attempt keeping an edit to protected `runner/stacks.py`; Claude finished it. Qwen merged 06 (attempt 2) and 07 (attempt 1), each with a real defect past green gates: 06's logs page never refreshed and answered 500 on Docker's real time format, and 07 drew a card's desk line twice and hid its crash. No checkpoint finding. Review round 1: one blocking, three should-fix (two in the lead's own runner code: Run reused an old image; a failed update outlived Stop), all fixed by the review; one nit reported. Score 6.
- **Q3:** Claude built 01 to 04 and 08 and finished 05; see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the replan step (04) paid for itself: it found two things developers needed in protected `runner/` and queued a lead ticket before they started. Same lesson as F210, again: a UI ticket that promises behaviour (a poll, a pause, a chooser that sends) passes on text assertions while doing nothing; its `tests:` must read the behaviour's markup or drive the browser.
- **Decisions affected:** ADR 46 item 6 (Run is now `up -d --build`, decided in review: the same fixed command).

### F242 (2026-11-13): a fast-lane card's review goes in the fast lane ([review](../reviews/f242-the-review-of-a-fast-lane.md))

- **Q1:** two tickets, both first time. The lead's runner ticket (01, D1 to D3) passed with Sonnet in 9 minutes ($0.49). Qwen's dashboard ticket (02, D4: three lines in `queued_jobs` and two tests on an existing pattern) passed in 79 minutes, with 3.9M tokens in and a peak context of 130,249 of 130,304: one step from the limit for a 7-line change. No checkpoint. Review round 1: no defect; two stale docstrings fixed by the review. Score 9.
- **Q3:** Claude built 01; Qwen built 02. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the card that makes reviews go with the lane wasn't in the lane itself: 02 waited about 4 h 40 min behind other cards' tickets after 01 merged, and its review was queued two seconds after the merge. A small ticket that copies an existing test pattern still filled Qwen's whole context; worth watching whether that repeats before acting.
- **Decisions affected:** none.

### F249 (2026-11-17): a sent-back plan shows on its way on the desk and its thread ([review](../reviews/f249-a-plan-is-being-sent-back.md))

- **Q1:** one ticket. Qwen merged it on attempt 2; attempt 1 stopped with no edit after 20 minutes. No checkpoint ran. Review round 1 found two should-fix problems, both fixed by the review. First, a sent-back proposal left its box once the runner picked the send-back up, and was never drawn dashed: half of D2 was missing. Second, the tests missed that case. Two nits went in the report only. Score 6.
- **Q3:** Qwen built 01, and Claude finished D2 in the review. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** an existing test row encoded the rule that D2 replaced. Qwen kept the row and added code that worked around it, so the gates stayed green and D2 stayed undone. Lesson: when a decision contradicts a test that already exists, the plan names the test, so the ticket says to update it. The plan also waited about 57 hours parked for Claude's limit, for a 1.5-minute Opus job.
- **Decisions affected:** none.

### F251 (2026-11-17): the top bar says how long the computer has been on ([review](../reviews/f251-i-want-to-see-computer-uptime.md))

- **Q1:** one ticket. Qwen's attempts 1 and 2 stopped with no edit. Then an Opus direction ($0.78), but it waited 1.5 h parked for Claude's window. Attempt 3 was rejected only by protected-paths, and the lead finished the ticket ($2.06). No checkpoint ran. Review round 1: no defect, three nits kept in the report. Score 8.
- **Q3:** Qwen built most of it in attempt 3. Claude replaced its eight bent assertions with a conftest fixture and added the page tests. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the direction itself put a protected test file in the developer's ticket, and pre-flight let it through. bug-64 makes pre-flight refuse that. Lesson: when a change spills into existing tests, look for a fixture before editing them.
- **Decisions affected:** none.

### F252 (2026-11-17): the Projects page's Open button opens a new tab ([review](../reviews/f252-make-the-open-app-with-docker.md))

- **Q1:** one ticket. Qwen merged it on attempt 1 in 12 minutes (4 steps). No checkpoint ran. Review round 1: no findings. Score 9.
- **Q3:** all Qwen's. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** F249's lesson applied. The plan named the existing assertion that stated the old rule (`'target="_blank"' not in row`) and told the ticket to turn it around, and Qwen did exactly that. The ticket waited about 3 h in the queue behind larger cards for 12 minutes of work.
- **Decisions affected:** none.

### F254 (2026-11-17): the allowance takes less height on a phone ([review](../reviews/f254-on-mobile-each-allowance-box-take.md))

- **Q1:** one developer ticket at difficulty 3 (phone CSS, one template wrapper). Qwen 0/3: two attempts stopped with no edit, and one rewrote the template, which broke the wide screen and missed the height. A direction ($0.62) waited about 1.5 h for Claude's window. Opus finished it in 19 minutes ($2.09). No checkpoint. Review round 1: two nits, reported only. Score 8.
- **Q3:** Claude's work, after about 1 h 50 min of Qwen attempts that merged nothing. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** F9 had already learned that a phone layout is the lead's, and the plan routed it to the developer anyway, as with F84, F172 and F170's two-page tickets: a routing rule in the lead's notes doesn't reach the planner. The escalation added developer note 13 (a phone regroup is CSS on the template's own order, with a worked example). If the next one is still misrouted, it needs a pre-flight check.
- **Decisions affected:** none.

### F164 (2026-11-17): plant a review's ideas straight from the review ([review](../reviews/f164-i-like-reading-the-milestone-reviews.md))

- **Q1:** 8 tickets, all merged on attempt 1. Four were Qwen's: f164-02, then three fix tickets, one after each checkpoint (02b, 04, 05). Four were lead tickets for Sonnet (01, 06, 03, 07). Review round 1: two should-fix findings and three nits; the lead fixed four of them itself. Score 7.
- **Q3:** Qwen did about 2 h of developer work. Sonnet took about 51 min ($1.29), 25 days later, behind higher cards on the board. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** each checkpoint found the next case of one matching function. Each local fix added a loop for that case, so the function ended with three loops, two of them dead, and it still matched across ideas. After the second fix ticket on one function, the lead would do better to rewrite it from the decision's rule. That is now a Factory idea in the review.
- **Decisions affected:** none.

### F222 (2026-11-17): the board's list is the only order, and a plan you approve goes last ([review](../reviews/f222-when-milestones-plans-get-approved-do.md))

- **Q1:** four lead tickets (`runner/` is protected), all passed on attempt 1: three on Opus and 01 on Sonnet. No checkpoint. Review round 1 found one should-fix (no test for a seed approved straight from idea) and one template nit, both fixed by the review, plus one nit reported. Score 8.
- **Q3:** all Claude's. 04, which removed the field everywhere and wrote the one-off move, cost $12.71, most of the build. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** retiring a field in two steps paid off: first the new source of truth also writes the old one, then the old one goes. Main was right after every ticket, and the runner's own move did the data change with no hand edits. The tickets waited about 4.5 days on the week's pace hold for lead tickets. Dropping a column made every before picture fail (500): the old code can't run on the new database.
- **Decisions affected:** none (ADR 45 as accepted).

### F259 (2026-11-18): the week's pace on the Planning room too ([review](../reviews/f259-the-pace-indicator-is-only-on.md))

- **Q1:** one developer ticket at difficulty 3 (a macro moved, one context key, a template line). Qwen merged it on attempt 2; attempt 1 stopped with no edit after 20 minutes; 49 minutes in all, 3.4M tokens in. No checkpoint. Review round 1: two should-fix (the "Last hours" plate never shown on `/planning`; the ticket's test file never touched) and one nit, all fixed by the review. Score 5.
- **Q3:** all Qwen's in the build. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the gate passed a ticket whose `tests:` file the branch never changed, so "the listed tests pass" was met by the old tests alone, and the one untested Done-when line was the one left undone. This is the F61, F77, F206 and F230 pattern in its plainest form, and the cheapest one to check: the review proposes a gate that fails a ticket whose branch touches none of its `tests:` files.
- **Decisions affected:** none.

### F264 (2026-11-18): the pace orders the line, it never stops it ([review](../reviews/f264-the-factory-should-never-stay-idle.md))

- **Q1:** two lead tickets on Sonnet (01, 03), both passed on attempt 1 in 19 and 33 minutes; one developer ticket at difficulty 2 (02, the Overview's words) that Qwen merged on attempt 3 after a stop with no edit and a timeout, under an Opus direction ($0.58); about 2 h 37 min of Qwen. No checkpoint. Review round 1: four should-fix findings and three nits; the review fixed the four itself, all of them places that still said the old rule. Score 7.
- **Q3:** the pick and the parks were Claude's; the words Qwen's. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the idle the card was about lasted about 6 hours (02:04 to 08:11), and ended once the owner planted it. A rule change of this kind lives in more places than its tickets list: the pick, the dry run, the idle line, the Overview's plate, row, legend and tooltips, the desk items and `docs/workflow.md`. The plan named the first four and the review found the others. A plan that changes a rule should start by searching for the rule's own words (here "use reserve", "your 25%", "start only under it").
- **Decisions affected:** ADR 50 as accepted; ADR 44 items 1, 6 and 8 and ADR 16 items 1 and 3 amended by it.

### F71 (2026-11-18): the test gates on workers, and the browser tests on a fake clock ([review](../reviews/f71-i-suspect-we-might-need-to.md))

- **Q1:** two lead tickets, both passed on attempt 1: 04 (the gates) on Sonnet in 10 minutes, 03 (the browser tests) on Opus in 39 minutes after a 13-minute start lost to the 5-hour limit. No checkpoint. Review round 1: one should-fix in a test (fixed by the review), two points left for later, two reported. Score 8.
- **Q3:** all Claude's. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the fake clock took the slowest browser test from 36 s to under 4 s, but `check-all` only from 271 s to 246 s: on 16 workers the suite is now set by its 3,600 tests, not by its waits. A test written to prove "nothing happened" can pass for a reason it never names: the thread test's 5 s wait sat inside the page's 10 s scroll hold, so it never tested the typing hold its name promises. A mutation of the exact rule a test names is the check that finds this.
- **Decisions affected:** none.

### F144 (2026-11-18): a review reads the real page before the tests ([review](../reviews/f144-a-review-should-open-the-real.md))

- **Q1:** one lead ticket (prompt text in the protected `runner/`), passed on attempt 1 in 9.6 minutes. No checkpoint. Review round 1 found nothing. Score 9.
- **Q3:** all Claude's, about 101k token-equivalents for the build. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the card waited three weeks after its plan, first for ADR 37 to be accepted and then for its place in the board order. This review got the new brief itself; it had nothing to look at, since the diff changed no page, and its report says so in the lines ADR 37 item 3 asks for. Whether the rule catches anything shows only on the next page milestones.
- **Decisions affected:** ADR 37 as accepted (amends ADR 28 item 5 for reviews).

### F122 (2026-11-19): start a new project from the Projects page ([review](../reviews/f122-new-project-from-the-projects-page.md))

- **Q1:** four lead tickets (01–03 on Opus, the replan 04 on Sonnet), all passed on their first real attempt (03 parked 2 h 20 on the usage limit first); the page ticket 05 was the local model's and failed three times (two 20-minute no-edit stops, one timeout) before the lead finished it from its branch. No checkpoint. Review round 1: one should-fix (a refused new project lost the owner's idea once its plate went; fixed by the review), one nit fixed, two left for later, one reported. Score 8.
- **Q3:** the runner side all Claude's (about $12); the local model spent 2 hours on 05 for nothing kept. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a new request kind that carries the owner's words must join `owners_words` and `_WORKED` when it is made, or its refusals reach no desk; no ticket owned that here. The replan after three lead tickets made 05's context exact, but a page with a JS form, a template and four station states was still too wide for the local model.
- **Decisions affected:** ADR 48 as built.

### F272 (2026-11-24): the top bar says how long the job has run and which attempt it is ([review](../reviews/f272-i-want-to-know-from-the.md))

- **Q1:** one developer ticket (top bar markup and its browser tests). The local model failed three times: two 20-minute stops with no edit, then a timeout after a direction, which broke 17 tests with a Jinja `{% set %}`. The lead finished it from the branch with 17 new tests. No checkpoint. Review round 1: one should-fix (the setup job's time was untested; the review added the cases), two nits reported. Score 8.
- **Q3:** the local model spent about 1 hour and 6.3M tokens on nothing that was kept; the rest was Claude's. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** this is the second time running (after F122's 05) that a page ticket with browser tests went to the local model and came back unusable. For the top bar's markup and its browser tests, F17's rule already gives such work to the lead; the plan didn't apply it. `.softfield/developer.md` now carries the top bar's worked example.
- **Decisions affected:** none.

### F285 (2026-11-24): Copilot pre-reviews a finished milestone while Claude is out ([review](../reviews/f285-i-think-i-said-at-some.md))

- **Q1:** two lead tickets on Sonnet (the job, then when it runs), each passed on attempt 1 in 7 and 12 minutes; one developer ticket (two dashboard labels) passed on the local model's first attempt in 37 minutes. No checkpoint. Review round 1: two should-fix in protected `runner/` code, both fixed by the review (the pre-review was given every file merged since the milestone began, F97's included; a finding that filed no ticket kept Copilot's own route instead of `report`), two nits reported. Score 8.
- **Q3:** the runner side Claude's (about $1.25 for the two lead tickets); the local model's 2.4M tokens built the labels. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a milestone's "files changed since its start" is wrong whenever the board interleaves cards, which is now the norm; any new job that reads one milestone should take its tickets' own merges, as `_merge_files` does. A test that passes the expected value in its input (`route="report"`) can't show that the code sets it. No live pre-review has run yet: Copilot's first ones are the evidence for ADR 51's three-round limit.
- **Decisions affected:** ADR 51 as built, with the file list from the tickets' merges (D1's tag-then-merges named the tag first).

### F273 (2026-11-24): forget an archived project from the Projects page ([review](../reviews/f273-i-need-the-ability-to-forget.md))

- **Q1:** one lead ticket (01, the request kind, runner side) passed on Sonnet's first attempt in 11 minutes ($0.25). One developer ticket at difficulty 2 (02: the button, the question, the browser tests) failed three times on the local model, a timeout and then two ruff failures, one of them after an Opus direction ($0.69). The lead finished it from the branch in 19 minutes ($2.25). No checkpoint. Review round 1: one should-fix (the runner's "app is up" refusal was tested for Running only), fixed by the review; one nit left for later and one only reported. Score 8.
- **Q3:** the local model spent about 2 h 30 min on 02 for markup the lead mostly kept, but its opener never fired (`hx-on::click`) and it had patched around that with a page-wide listener. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the same day, f124-02, f262-02 and f273-02 (Projects-page buttons with Playwright tests) all escalated. This is the fourth such case, after F122's 05 and F272. F17's rule already sends this work to the lead, but the plans keep routing it to the developer. The escalation turned the `hx-on::` mistake into a test. Routing still needs a check, which the review offers as a Factory idea.
- **Decisions affected:** none.

### F124 (2026-11-24): pause one project from the Projects page ([review](../reviews/f124-pause-one-project-from-the-projects.md))

- **Q1:** one lead ticket on Opus (01, the request kinds and the runner's hold) passed on attempt 1 in 10 minutes. 02 (the Projects page button, browser tests) failed three local attempts, one after a direction, and the lead finished it in 8 minutes. 03 (Next in line) passed on the local model's second attempt but missed its goal. No checkpoint. Review round 1: one blocking (a paused project's tickets still listed as next), one should-fix test and one nit, all fixed by the review; one should-fix sent to a developer ticket (f124-04, the plate redraws when done); one nit reported. Score 6.
- **Q3:** the local model spent about 3 h on 02 and 03 together; 02's work was mostly replaced. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** 03 passed with green gates because its tests' paused project had no tickets: a "leaves X out" test needs X in its fixture. The fifth Projects-page button ticket to escalate this month (see F273): 02 kept changing the protected `ask` response; `.softfield/developer.md` now names the pattern.
- **Decisions affected:** none.

### F305 (2026-11-26): find what writes terabytes to the SSD, and keep test temp files in memory ([review](../reviews/f305-i-am-a-bit-concerned-looking.md))

- **Q1:** two lead tickets (01 measure on Sonnet, $0.42; 02 move the temp root on Opus, $1.16), each passed on attempt 1. No developer work, no checkpoint. Review round 1: one blocking finding: two sandbox tests fail once the temp root is in `/dev/shm`. 02's gate ran on the old runner and so never ran there. Three should-fix findings: the free check read the tmpfs quota, not the memory; a nested command could re-choose the root; `look disk` didn't show the new root. All four were fixed by the review, and one nit is left for later. Score 8.
- **Q3:** Claude only. The measured gain: a check wrote 7.4 GB before and 0.0 to 0.1 GB after.
- **Q5:** see the review's numbers.
- **Anything else:** a runner change only takes effect at the runner's next start, so a ticket that changes where or how checks run is gated under the old behaviour. Here that let a red suite merge. A ticket like that needs one check on the new code inside its own job, not only the gate.
- **Decisions affected:** none.

### F132 (2026-11-27): one view of the whole factory: the bar, the Overview, Jobs, Runs, Timeline and the floor ([review](../reviews/f132-the-overview-shows-the-whole-factory.md))

- **Q1:** two lead tickets on Opus (02 the Overview's live part, $4.49; 05 the floor, $6.58), each passed on attempt 1 after 02 was once parked for Claude's window. Eight developer tickets on the local model: 04, 06, 09 and 10 on the first attempt; 07 on the second; 03 and 08 on the last attempt after a direction; 01 escalated after two gate timeouts. Two checkpoints filed 09 and 10, both passed first time. Review round 1: two should-fix findings, fixed by the review (a blocked ticket in another project linked to the picked project's page, a 404; `away_every` copied each ticket field by field), one should-fix test fixture made real-shaped, and three nits (one fixed, two reported). Score 8.
- **Q3:** most of the code by line count is the lead's (02, 05). The developers did the six smaller page tickets, at about 12 h of local-model time in all. See the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a factory-wide view needs a check on every link it draws, including the ones the ticket didn't touch. 03 made `blocked_ids` cross-project, but the summary line's link was older markup, so neither the developer nor the checkpoint read it. 03's first two attempts stopped "no edit after 20 min" while still reading the card and its mock-up: a ticket that sends the developer to a large card should quote the lines it needs.
- **Decisions affected:** none.

### F262 (2026-11-27): archive a project, off the picker, its tickets wait ([review](../reviews/f262-i-want-ability-to-archive-a.md))

- **Q1:** f262-01 (the request kinds and the runner's skip) on the lead. f262-02 (the Projects-page button and bay) and f262-03 (the stretch: the floor) each failed their local attempts, a 75-minute timeout after the direction among them, and Opus finished each in under 20 minutes. No checkpoint. Review round 1: one should-fix fixed by the review (unarchive kept the old place), one should-fix sent to the local model (f262-04, redraw when done), two nits reported. f262-04 passed on its first local attempt in 26 minutes. Round 2 found it blocking: with no `select`, the whole page was swapped into the section, and the order script kept the old form. The review fixed both. Score 7.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a partial-redraw test that only looks inside the redrawn part can't see the page doubled around it. Redraw tests should check that the page's sections appear once (offered as a Factory idea). The sixth Projects-page button ticket to escalate this month.
- **Decisions affected:** none.

### F312 (2026-11-30): tidier commit messages, the owner as author, true co-authors ([review](../reviews/f312-looking-at-how-commits-are-made.md))

- **Q1:** three lead tickets, no developer ticket and no checkpoint. f312-01 on Sonnet ($1.42), f312-02 on Sonnet then Opus after Sonnet's check-all failed ($0.56 + $0.38), f312-03 on Opus ($4.07). Review round 1: two should-fix and two nits fixed by the review (a bug's merge subject lost its number; `softfield init` still authored as the runner; the pre-review's subject; a test for the default co-author), two nits reported. Score 8.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** retiring a constant needs a grep for its literal value too: `setup.py` wrote the runner's identity by hand and kept it.
- **Decisions affected:** ADR 00 A4's table of who makes each commit is now in `docs/workflow.md` with a co-author column.

### F294 (2026-12-01): Sonnet takes a developer ticket's attempt 3; Opus writes no direction ([review](../reviews/f294-this-was-a-suggestion-card-is.md))

- **Q1:** five lead tickets (01 and 06 on Opus, $8.45 and $3.70, 01 parked four hours for Claude first; 02, 03, 05 on Sonnet, under $0.45 each) and one developer ticket (04, Qwen, first try). A Copilot stand-in checkpoint filed 07 and 08 on the tests, both passed first try on Qwen. Review round 1: one blocking (the `[roles] last-attempt` switch was never set, so from 12:30 Qwen took attempt 3 with no help at all, and failed all three), three should-fix and one nit, all fixed by the review. Score 7.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a plan step that is "not a ticket" (a config switch) has no owner in the run: the review found it undone and the factory running on the old half of the change. Retiring a role also needs a sweep of the lead's own instructions and the brief's sections.
- **Decisions affected:** ADR 58 item 6 is set on this machine.

### F338 (2026-12-03): developers read long files in parts; an attempt that loses its reading stops at once ([review](../reviews/f338-a-quarter-of-developer-attempts-still.md))

- **Q1:** three lead tickets on Sonnet, each merged first try ($0.30, $0.70, $0.47). Review round 1: one nit (three copies of a test helper), reported only. Score 9.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the cause of a quarter of no-edit stops was in the streams all along: a step's prompt shrinking means the window was cut. A card that replays real step sizes from the streams gives its tests their numbers directly.
- **Decisions affected:** F208 D3's 35-minute finish is gone; the weekly report should check whether no-edit stops fall under 10%.

### F123 (2026-12-03): drag projects into order on the Projects page ([review](../reviews/f123-projects-page-drag-to-reorder.md))

- **Q1:** one lead ticket on Opus (01 shared-order-script, the board's drag moved into `order.js`, $1.12, 4 minutes, the board's tests unchanged). Two developer tickets: 01 projects-drag (the rows) passed on Qwen's first attempt in 35 minutes; 02 (the drag, the bar, the send, browser tests) timed out twice on Qwen, 76 minutes each, and Sonnet's attempt 3 finished it in 7 ($0.87). No checkpoint. Review round 1: three should-fix and one nit; the review fixed three (a copied button maker, no test of Cancel, a stale test name), and one goes to Qwen (f123-03, the marks go once the runner takes the order). Score 8.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** the seventh Projects-page ticket with browser tests to fail on the local model this month; 02 was rated 4 and corrected to 6. Replacing an htmx form with a `fetch` loses what the htmx answer did (here, polling the request until done): such a ticket should name what the old answer showed. F124 and F262 needed the same "redraw when done" fix.
- **Decisions affected:** none.

### F284 (2026-12-04): Run and Stop show what the app is doing, with its logs on its plate ([review](../reviews/f284-i-find-the-docker-run-buttons.md))

- **Q1:** one lead ticket on Sonnet (01, the detached start, the record and the build log, $1.09, 8 minutes) and two developer tickets on Qwen, each passed at its first attempt (02 the busy row, 30 minutes; 03 logs in the plate, 36 minutes). No checkpoint. Review round 1: four blocking and six should-fix, all on 02 and 03, all fixed by the review: the row's refresh never ran on the real page (an old `liveIdle` bug: a checkbox without a value attribute held every poll on /projects), the Logs box had no script, polled Docker every 5 s while hidden and was added again at every refresh. Score 4.
- **Q3:** Qwen 2 of 2 first time on its gates, 0 of 2 working in a browser.
- **Q5:** see the review's numbers.
- **Anything else:** a UI ticket whose tests only read attributes can pass every gate and do nothing; Done when lines that say "pressed, it opens" or "refreshes" need a browser test named in `tests:`. The local model copied a mock-up's sample values as rules (`data-tail="duck"`).
- **Decisions affected:** none.

### F318 (2026-12-04): one Jinja macro for the plant-and-ask button and its words ([review](../reviews/f318-simpler-the-plant-button-and-its.md))

- **Q1:** one developer ticket on Qwen (01, passed at attempt 2, 64 minutes). No checkpoint. Review round 1: one should-fix (the new test repeated two existing ones) and one nit (an unused import), both fixed by the review; one nit reported. Score 8.
- **Q3:** see the review's numbers.
- **Q5:** see the review's numbers.
- **Anything else:** a refactor ticket that asks for a new test of unchanged behaviour sets up tests-fail-on-main to fail the first attempt; ask for a structural check that fails before the change.
- **Decisions affected:** none.

### F360 (2026-12-08): Start it answers where it was pressed ([review](../reviews/f360-i-created-a-new-project-and.md))

- **Q1:** three developer tickets on Qwen (01 passed first time; 02, a checkpoint fix, passed at attempt 2 after a 75-minute timeout; 03, a test fix, passed first time). One checkpoint (copilot-auto), two findings, both confirmed. Review round 1: three blocking and two should-fix, all fixed by the review. Score 3.
- **Q3:** Qwen passed its gates, but its feature never worked on the real page.
- **Q5:** see the review's numbers.
- **Anything else:** tests that dispatch htmx events by hand, with tidier text than the runner writes, pass on a page whose real path is broken (an inherited `hx-target`, a TDZ error, a case-sensitive match). A done path must be tested through the request's own poll. A checkpoint's second fix to the same browser code belongs to the lead.
- **Decisions affected:** none.

### F351 (2026-12-14): the planner sees how its difficulty scores played out ([review](../reviews/f351-why-are-there-rarely-tickets-developer.md))

- **Q1:** two lead tickets on Sonnet (01 the scores part, 4, $0.49, 7 minutes; 02 the rubric, 1, $0.16, 2 minutes), each passed first time. No checkpoint. Review round 1: two should-fix, both fixed by the review: a copied attempt-counting rule, now shared with the ratings, and a test with a tidier developer id than the live one. One nit reported. Score 8.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** a new reader of the same jobs (here, first attempts) should call the rule the ratings already use, not restate it.
- **Decisions affected:** none.

### F177 (2026-12-15): planner replies record their own cost and always start fresh ([review](../reviews/f177-planner-replies-cost-half-of-claude.md))

- **Q1:** two lead tickets on Sonnet (01 the meter, 3, $0.30, 4 minutes; 02 fresh replies, 2, $0.30, 4 minutes), each passed first time. No checkpoint. Review round 1: two should-fix, both fixed by the review: the backfill still added up a resumed retry's running totals, and a merged card's thread was read by one fresh reply only, then lost. One nit reported. Score 8.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** when a change takes away what a session remembered, check each "read once" in that path: it assumed the memory.
- **Decisions affected:** none.

### F366 (2026-12-15): a refactor ticket skips "tests fail on main", and content needs no tests ([review](../reviews/f366-let-a-ticket-the-planner-marks.md))

- **Q1:** two lead tickets (01 the refactor field, skip and pre-flight rule, 6 minutes; 02 content paths and `tests: []`, 7 minutes), each passed first time. No checkpoint. Review round 1: one should-fix, fixed by the review: developer.md note 1 still told a developer to block when a new test passes before the change, the exact shape of a refactor's pinning test. One nit reported. Score 8.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** when a gate is relaxed, search every instruction and note for the old rule, not only the files the card names.
- **Decisions affected:** ADR 61 (built as accepted).

### F391 (2026-12-16): the Top plate turns into Bottom near the top of a long page ([review](../reviews/f391-the-backlog-for-softfield-is-getting.md))

- **Q1:** one developer ticket at difficulty 2 (base.html's scroll script, one CSS rule, browser tests). Qwen 0/2: a 75-minute timeout on 3M tokens, then "no edit after 20 min"; Sonnet's attempt 3 finished it in 10 minutes for $0.43. No checkpoint. Review round 1: two should-fix, both fixed by the review: the plate now shows at load, so the browser tests' "wait until shown" waited for nothing and the old Top-press test could press Bottom (it failed once in a full run); and the face switch was written out twice. Two nits reported. Score 7.
- **Q3:** Qwen failed on Playwright scroll-timing tests, not on the feature.
- **Q5:** see the review's numbers.
- **Anything else:** when a change makes an element visible from the start, check every old test that waits for it to appear: the wait now returns at once.
- **Decisions affected:** none.

### F388 (2026-12-17): no test reads the project.md a Memory keep writes; one string says what each memory scope means ([review](../reviews/f388-lead-suggestion-keeping-backfill-lines-on.md))

- **Q1:** one developer ticket at difficulty 2, tests only (Qwen, first attempt, 10 minutes), and one lead ticket at difficulty 2 (Sonnet, 2 minutes, $0.19), each passed first time. The checkpoint after f388-01 found nothing. Review round 1: one should-fix, fixed by the review: the `_kept` skip the ticket said to remove if unused was left in, and it never fired. Score 8.
- **Q3:** Qwen did the main change cleanly but skipped the ticket's conditional removal.
- **Q5:** see the review's numbers.
- **Anything else:** a "remove it if nothing needs it" in a ticket needs the fact to check named, or the developer leaves the code in.
- **Decisions affected:** ADR 59 item 1 (the briefs now say what it says).

### F393 (2026-12-17): every merge runs the project's end-to-end tests ([review](../reviews/f393-run-a-project-s-end-to.md))

- **Q1:** one lead ticket (f393-01, first attempt, 7 minutes). No checkpoint. Review round 1: one blocking finding, fixed by the review: the check went into check-all only, but a developer's pass merges on the task gates, so the merges ADR 63 aimed at still skipped the tests. Now a gate too, with the red-main path. One nit fixed, one reported, one for later. Score 6.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** the card and the ADR both took "every merge waits on check-all" as fact without checking the developer's merge path. The plan was built exactly and still missed.
- **Decisions affected:** ADR 63 items 2–3 now hold for developer passes as written.

### F293 (2026-12-17): the planner stops telling the owner what the dashboard already says ([review](../reviews/f293-a-lot-of-conversation-points-are.md))

- **Q1:** one lead ticket at difficulty 2 (f293-01, first attempt, under 5 minutes). No checkpoint. Review round 1: two should-fix, both fixed by the review: D3 wrote the rule into the package's default owner.md, against ADR 59 and hidden by this machine's own owner.md, so it now ships in lead.md; and the new bullet contradicted the bare-"go" bullet above it. One nit fixed in passing. Score 7.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** a card planned before an ADR changed the rules was built as planned without being checked against that ADR. A prompt rule added next to an older one needs a read of the whole list: the tests check wording, not agreement.
- **Decisions affected:** ADR 59 item 8 (the rule is craft, in lead.md).

### F202 (2026-12-22): while main fails its tests, only the ticket that mends it runs ([review](../reviews/f202-while-main-is-red-hold-tickets.md))

- **Q1:** two lead tickets by Sonnet (f202-01, f202-02), one attempt each, about 3 minutes and $0.31–0.37 apiece. No checkpoint (no developer merges). Review round 1: two should-fix, both fixed by the review. First, the checks main passes again never left the red main's list, so a main whose tests were mended kept every ticket held. Second, docs/workflow.md still said "Developer tickets go on". One nit is left for later: the owner's item isn't rewritten when a mender is found. Score 8.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** the plan said how checks join the list (D2) but not how they leave it, and the ticket's test pinned that gap down as intended. When a plan makes saved state grow, it must also say what makes it shrink.
- **Decisions affected:** ADR 47 item 2 (a check main passes again leaves the list; main is still mended only when all of them pass).

### F298 (2026-12-22): the History page, and While you were away in one line per card ([review](../reviews/f298-after-the-queue-page-i-want.md))

- **Q1:** seven tickets: two by the lead, first attempt; three finished by Sonnet after two local failures each; two by the local model, first attempt. Review round 1: one blocking and one should-fix on the Play bar, both fixed by the review; one should-fix on the start plate, sent to a developer ticket (f298-08); two should-fix repetitions, one fixed and one sent to a ticket (f298-09). Round 2: f298-09 did its job; f298-08 merged at its first attempt without its first Done when line (still one plate a chapter), so the review fixed the plate itself. Score 5.
- **Q3:** three of the four tickets the local model passed first time (f298-03, f298-06, f298-08) missed several of their own Done when lines with every gate green, and no checkpoint read them. "The tests fail without the change" doesn't help when the test asserts only the part that was built.
- **Q5:** see the review's numbers.
- **Anything else:** the new Play test pressed one button once and expected "Step 2", which wrote the fault down as intended. The plate test counted three plates because the fixture's chapters hide the missing ones.
- **Decisions affected:** none.

### F336 (2026-12-22): a project set up before a step existed gets a card for the steps it missed ([review](../reviews/f336-when-a-project-is-set-up.md))

- **Q1:** two lead tickets, each first attempt: f336-01 by Sonnet (difficulty 3, under 3 minutes, $0.41), f336-02 by Opus (difficulty 5, 4 minutes, $2.08). No checkpoint. Review round 1: one nit fixed by the review (nothing tied the setup guide to the list, so a step added to the guide alone would never be offered), one for later (the runner's words show as "Your note"), one reported. Score 8.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** the first card it planted was a wrong one: F409 offered Run to Softfield, which ADR 46 leaves out by name. The lead said so and drafted nothing, for $1.00. A plan that checks every project should first list what the check says of each project there is.
- **Decisions affected:** none.

### F355 (2026-12-22): the queue shows what works now first, and jobs that can't go are in Waits ([review](../reviews/f355-the-queue-page-put-jobs-go.md))

- **Q1:** four tickets. f355-01 and f355-04 by the lead (Sonnet), first attempt; f355-02 (a page, difficulty 3) finished by Sonnet after two local failures; f355-03 (tests only) by the local model, first attempt. Two checkpoints read the page and asked only for better tests. Review round 1: six should-fix and one nit, all fixed by the review; four of the should-fix were in code a checkpoint had read. Score 6.
- **Q3:** the local model failed the page ticket twice (a timeout, then a failed attempt) and passed the tests-only one.
- **Q5:** see the review's numbers.
- **Anything else:** two fix tickets in a row on one test, and neither asked whether the row could be seen: the sticky top bar covered it on a wide screen. The page's fixture kept a job in a group the runner had stopped storing, which also hid an older scroll fault. A ticket that changes what the runner stores should list the page tests whose fixtures copy it.
- **Decisions affected:** none.

### F398 (2026-12-22): Simpler lines from reviews gather on one clean-up card, three at a time ([review](../reviews/f398-let-one-card-gather-several-small.md))

- **Q1:** one lead ticket at difficulty 4 (f398-01, Sonnet, first attempt, 4 minutes, $1.16) and one developer page ticket at difficulty 3 (f398-02), finished by Sonnet in 5 minutes for $0.23 after two local failures. No checkpoint. Review round 1: two should-fix, both fixed by the review: every old Simpler line read "Gathered" though it had a card of its own, and a weekly report's Simpler idea kept the three Plant buttons. One nit reported. Score 7.
- **Q3:** the local model failed the page ticket twice: an hour that ended with its context full, then no edit in 20 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** a new word for a state must be checked against the records that already have that state. The test's fixture named an ordinary card as the clean-up card, so it asserted the fault.
- **Decisions affected:** none.

### F381 (2026-12-23): Skip stops the job in hand, keeps its work, and the next job goes ([review](../reviews/f381-i-want-the-ability-to-skip.md))

- **Q1:** one lead ticket at difficulty 6 (f381-01, Opus, first attempt once Claude's limit let it start, 16 minutes, $8.13) and one developer page ticket at difficulty 3 (f381-02), finished by Sonnet in 7 minutes for $0.83 after two local failures. No checkpoint. Review round 1: one blocking (under `softfield run` the skipped ticket was taken again at once) and six should-fix, all fixed by the review; one nit for later. Score 5.
- **Q3:** the local model failed the page ticket twice: 75 minutes to a timeout on `ruff`, then `task-tests`.
- **Q5:** see the review's numbers.
- **Anything else:** the skip's end-to-end test drove `runner run` for one project, where the queue loops on; the owner runs `softfield run`, whose turn ends after one ticket. A change to the pick needs a test through `project_round`.
- **Decisions affected:** F381 D6: a review can't be skipped.

### F412 (2026-12-23): The menu in the owner's order ([review](../reviews/f412-reorder-the-menu-i-want-queue.md))

- **Q1:** one developer ticket at difficulty 2 (f412-01), finished by Sonnet in 4 minutes for $0.19 after two local failures. No checkpoint. Review round 1: two should-fix on tests (one loosened, one with its cases thinned out) and one nit, all fixed by the review. Score 8.
- **Q3:** the local model ran out of time after 75 minutes with two tests failing, then made no edit in 20 minutes. Since 9 December, a second local attempt after a timeout passed 4 times out of 20.
- **Q5:** see the review's numbers.
- **Anything else:** a test that holds an order in a file the ticket doesn't list gets loosened rather than updated. A plan that changes an order should search every test for it.
- **Decisions affected:** none.

### F414 (2026-12-23): A starred reply goes before every project's other replies ([review](../reviews/f414-i-m-not-sure-planting-on.md))

- **Q1:** one lead ticket at difficulty 4 (f414-01, Sonnet, first attempt, 6 minutes, $0.74). No checkpoint. Review round 1: one should-fix, fixed by the review (the ticket pass was switched off in two places), and one nit for later (the desk counts a reply's place in its own project only). Score 9.
- **Q3:** no local model on this card.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket named each case to test through `project_round` with real turns, the lesson of F381, and the review found no fault in the behaviour.
- **Decisions affected:** F333 D2's "Within one project only" is replaced by F414 D1.

### F407 (2026-12-23): Claude Code updates itself daily, and a new model is told once ([review](../reviews/f407-there-s-a-new-model-for.md))

- **Q1:** two lead tickets at difficulty 4 and 3 (f407-01 and f407-02, Sonnet, both at the first attempt, 4 and 5 minutes, $0.98 and $0.97). No checkpoint. Review round 1: three should-fix, all fixed by the review (one failed try after days with the runner off reached the desk; turning the update off left its item open; the lookup of a machine-wide item existed twice). Score 8.
- **Q3:** no local model on this card.
- **Q5:** see the review's numbers.
- **Anything else:** a rule counted in days needs a test with the runner off for some of them: the ticket's words, "no worked update in the last three days", were built as written and counted days nothing was tried.
- **Decisions affected:** none.

### F415 (2026-12-23): Run this now on a row of the queue: it goes next, once ([review](../reviews/f415-on-any-row-of-the-queue.md))

- **Q1:** two lead tickets, both at the first attempt: f415-01 at difficulty 6 (Opus, 12 minutes, $4.92) and f415-02 at difficulty 4 (Sonnet, 9 minutes, $1.18). No checkpoint. Review round 1: two should-fix, both fixed by the review (the page said Copilot's pre-review can be stopped, which the runner never does; Skip's and Run this now's scripts repeated the same lines), and one nit for later (a refused press says why nowhere on the page). Score 9.
- **Q3:** no local model on this card.
- **Q5:** see the review's numbers.
- **Anything else:** the pick was tested through `project_round` with two projects, F381's lesson, and the review found no fault in the runner. The page's rule for what can be stopped is its own copy of the runner's, and it missed one kind of job.
- **Decisions affected:** none.

### F405 (2026-12-23): The thread page reuses the desk's open-star lookup ([review](../reviews/f405-simpler-in-factory-dashboard-thread-py.md))

- **Q1:** one developer ticket at difficulty 1 (f405-01): refused three times (the local model twice, Sonnet once), requeued by the lead as a refactor, then passed by the local model in 7 minutes. No checkpoint. Review round 1: one nit, older than the milestone and fixed by the review (a thread of an unknown project answered 500). Score 8.
- **Q3:** the local model's code was right at the first attempt; the ticket was out of date.
- **Q5:** see the review's numbers.
- **Anything else:** another card's ticket had landed the fix, with its test, the day before, so the new test could not fail on main. A ticket whose premise another ready ticket may change should depend on it.
- **Decisions affected:** none.

### F416 (2026-12-23): Skip a milestone's review, and go on from the same round ([review](../reviews/f416-let-me-skip-a-milestone-s.md))

- **Q1:** one lead ticket at difficulty 3 (f416-01, Sonnet, first attempt, 6 minutes, $1.17). No checkpoint. Review round 1: one should-fix, sent to a lead ticket (f416-02: Run this now still waits for a review, though the card said it wouldn't), and one nit for later (a skipped Claude job's cost isn't recorded). Score 8.
- **Q3:** no local model on this card.
- **Q5:** see the review's numbers.
- **Anything else:** the owner skipped this very review: it stopped in 22 seconds and resumed the same round and session 64 minutes later. The missed part was promised in the card's last line, but was in neither its Done when nor its ticket.
- **Decisions affected:** F381's "a review can't be skipped" is replaced by F416 D1; F415 D3's wait for a review goes with f416-02.

### F406 (2026-12-23): The desk's To sign off row says when the lead replied since the review ([review](../reviews/f406-the-desk-s-to-sign-off.md))

- **Q1:** three developer tickets: f406-01 at difficulty 3 (the local model failed three times, Sonnet finished it in 8 minutes, $0.54), then f406-03 (the checkpoint's fix, difficulty 3) and f406-02 (difficulty 2), both by the local model at the first attempt. One checkpoint, shared with F298: five findings, all confirmed, two faults missed. Review round 1: five should-fix and one nit, all fixed by the review. Score 6.
- **Q3:** the local model did the page and the fix; the fix parsed the row's text rather than moving one call, and lost words in a case no test had.
- **Q5:** see the review's numbers.
- **Anything else:** the rule was wrong on the first real row, on the other project's page: a plan approved and built outranked a newer open one. The tests held one reply per card; the real card had two plans and an approval note.
- **Decisions affected:** F382 D3's order and its words for an approved plan, and F406 D1's short form of them.

### F408 (2026-12-23): Drop the unused slept list from the fake_clock test fixture ([review](../reviews/f408-simpler-in-tests-runner-conftest-py.md))

- **Q1:** one developer ticket at difficulty 1 (f408-01), passed by the local model at the first attempt in 6 minutes. No checkpoint. Review round 1: no findings. Score 10.
- **Q3:** the local model did all of it: two lines removed, no test edited.
- **Q5:** see the review's numbers.
- **Anything else:** the review's one serial run of the runner and dashboard tests took 9 min 58 s, two seconds under the 10-minute cap on one command; bug-06 (ready) is the fix.
- **Decisions affected:** none.

### F411 (2026-12-23): Drop the repeated change-tag test from the queue page's tests ([review](../reviews/f411-simpler-in-tests-factory-dashboard-test-2.md))

- **Q1:** one developer ticket at difficulty 1 (f411-01), passed by the local model at the first attempt in 6 minutes. No checkpoint. Review round 1: no findings. Score 10.
- **Q3:** the local model did all of it: one repeated test removed, 27 lines, no other test edited.
- **Q5:** see the review's numbers.
- **Anything else:** the review's serial run of the runner and dashboard tests took 10 min, and went past the 10-minute cap on one command; it finished in the background. bug-06 is the fix.
- **Decisions affected:** none.

### F121 (2026-12-24): Projects on any main branch, in any language ([review](../reviews/f121-projects-not-on-main-or-not.md))

- **Q1:** six lead tickets at difficulty 3 to 6 (three by Opus, three by Sonnet), all at the first attempt, about 40 minutes and $11.49. No checkpoint. Review round 1: three should-fix and one nit fixed by the review, two for later, one nit reported. Score 8.
- **Q3:** no local model on this card: `runner/` is protected.
- **Q5:** see the review's numbers.
- **Anything else:** a mistake in one project's `[checks]` stopped the runner for every project; the tests held one project each. The proof ticket (f121-05) found three gaps in the four before it.
- **Decisions affected:** ADR 30 items 1 and 3 are now built in full; F204 D7 added a project's own guides to F121 D7.

### F255 (2026-12-24): A README that welcomes people who want to use or work on Softfield ([review](../reviews/f255-make-a-readme-up-to-date.md))

- **Q1:** one lead ticket at difficulty 4, by Sonnet, at the first attempt: 3 minutes and $0.83. No checkpoint. Review round 1: one should-fix and one nit, both fixed by the review. Score 9.
- **Q3:** no local model on this card: the plan gave the ticket to the lead, as every line had to be checked against the code.
- **Q5:** see the review's numbers.
- **Anything else:** the one wrong step was in the contributor's part: `check-all` on a fresh clone stops until `softfield setup` has run, which no test on the owner's computer shows.
- **Decisions affected:** none.

### F332 (2026-12-24): A one-page "What Softfield is", and a README that opens with it ([review](../reviews/f332-write-a-one-page-what-softfield.md))

- **Q1:** one lead ticket at difficulty 3, by Sonnet, at the first attempt: 3 minutes and $0.50. No checkpoint. Review round 1: one should-fix (dead links in the pages the new page leads to) and one nit, both fixed by the review. Score 9.
- **Q3:** no local model on this card: the plan gave the ticket to the lead.
- **Q5:** see the review's numbers.
- **Anything else:** a test planned for one new page missed the same fault in the pages beside it; the link test now reads all of `docs/` and `runner/instructions/`.
- **Decisions affected:** none.

### F342 (2026-12-24): Split the card page, thread and conftest tests by page ([review](../reviews/f342-split-tests-factory-dashboard-test-milestones.md))

- **Q1:** eight lead tickets at difficulty 3 to 4, by Sonnet: seven at the first attempt, one (f342-04) blocked once and passed after a replan; about 49 minutes and $8.15, plus $3.48 of planning. No checkpoint. Review round 1: three nits, two fixed by the review and one for later. Score 9.
- **Q3:** no local model on this card: every ticket moved code across several large files.
- **Q5:** see the review's numbers.
- **Anything else:** a file size written as a Done when went out of date in 19 days and blocked the ticket; sizes are now a target measured at the end (the card's D7).
- **Decisions affected:** none.

### F324 (2026-12-24): The Planning page loads in about a second on softfield ([review](../reviews/f324-the-planning-page-for-softfield-is.md))

- **Q1:** three developer tickets at difficulty 2 to 3 (f324-02, f324-05 and the checkpoint's fix f324-06), all by the local model at the first attempt, and three lead tickets at difficulty 2 to 4, all by Sonnet at the first attempt ($3.70). One checkpoint, shared with F417: one blocking finding, confirmed; one departure from the ticket missed. Review round 1: three should-fix and three nits, all fixed by the review. Score 8.
- **Q3:** the local model did the pages' single desk and the single refresh. Its code was right but for one swap target the ticket had named; its tests were weaker than its code.
- **Q5:** see the review's numbers.
- **Anything else:** two tests passed the "fails on main" gate only because the name they patch didn't exist there, and couldn't see the fault they were written for.
- **Decisions affected:** F324 D6 (a narrowed board isn't built a second time) and D7 (`/live/bar` still reads the queue).

### F204 (2026-12-24): A friend can install Softfield and use it on any project ([review](../reviews/f204-publish-softfield-to-pypi-with-ci.md))

- **Q1:** nine lead tickets at difficulty 1 to 6 (f204-02, f204-03 and f204-07's blocked run by Opus, the rest by Sonnet): eight at the first attempt, one (f204-07) blocked once by a test that fails now and then, and passed after two replans; $12.71, plus $4.80 of planning. No checkpoint. Review round 1: two should-fix (one fixed by the review, one for later) and one nit for later. Score 8.
- **Q3:** no local model on this card: `runner/` is protected.
- **Q5:** see the review's numbers.
- **Anything else:** the plan named one way Claude stops (a usage limit); an expired login and a lost connection took the same path and cost attempts too. This machine never shows it, because its local model takes over.
- **Decisions affected:** ADR 14 item 10 and ADR 15 item 12 (a refusal costs no attempt) now hold with no other developer left, and for an expired login.
- **After the review (2026-12-25):** five more lead tickets at difficulty up to 4 (f204-10 to f204-14), all by Sonnet at the first attempt: about 21 minutes and $3.44, plus $3.59 of planning. Their review, round 1: one should-fix and two nits fixed by the review, one nit reported. Score 8. Two tickets in a row each wrote a function that shows a value as TOML; the second didn't look for the first's. F204 D13 changes D2: `softfield setup` replaces existing settings, only with `--again`.

### F228 (2026-12-24): The Overview and Milestones pages draw in about a second ([review](../reviews/f228-loading-the-overview-page-is-slow.md))

- **Q1:** three developer tickets at difficulty 3 to 4, none passed at the first attempt: f228-01 and the checkpoint's fix f228-04 merged on their third attempt, after a direction; f228-02 escalated to Opus ($1.27). One lead ticket at difficulty 2, by Sonnet, at the first attempt ($0.60). Of the two checkpoint findings, the should-fix (by Copilot, standing in) was wrong and the nit right; two faults missed. Review round 1: two should-fix and two nits still open, all fixed by the review. Score 7.
- **Q3:** the local model's query rewrite kept the numbers right at first; the checkpoint's wrong finding then made it change them.
- **Q5:** see the review's numbers.
- **Anything else:** a checkpoint's finding said a merge had changed the numbers. The removed lines in the same diff, and the ticket itself, said the opposite. Neither the direction nor the next checkpoint noticed, and the new tests fixed the wrong rule in place.
- **Decisions affected:** none.

### F261 (2026-12-24): A short review on the card's thread ([review](../reviews/f261-the-review-notes-on-the-planning.md))

- **Q1:** one lead ticket at difficulty 2 (f261-01, Sonnet, 2 minutes, $0.28, after a skip by the owner), and one developer ticket at difficulty 3 (f261-02), finished by Sonnet in 10 minutes for $0.78 after two local failures. No checkpoint. Review round 1: three should-fix and one nit fixed by the review, one nit reported. Score 7.
- **Q3:** the local model failed `task-tests` twice in 94 minutes, mostly on older browser tests that press buttons now inside a closed fold.
- **Q5:** see the review's numbers.
- **Anything else:** both faults on the page came from real sheets the tests didn't copy: wrapped lines, and "None." as a bullet.
- **Decisions affected:** F216 D13 is replaced by F261 D2; F261 D3's "or line end" now means the end of the item.
- **Sign-off round 2 (2026-12-26):** four tickets. f261-03 (difficulty 3) and the checkpoint's fix f261-06 by Qwen at the first attempt; f261-04 (difficulty 4, two pages) by Sonnet in 9 minutes ($0.75) after one failed Qwen attempt and one the owner stopped; f261-05 (difficulty 2, lead) by Sonnet ($0.27). Four checkpoint findings, all confirmed; they missed that a second round folds "Not done yet" away. Review: two should-fix and two nits, all fixed by the review. Score 7. Real stored sheets again held what the tests' samples didn't: the runner's report markers, shown as text. F261 D6 to D9 replace D2's tally and part of D4.

### F402 (2026-12-24): A kept memory line links to where it came from ([review](../reviews/f402-each-kept-memory-line-could-show.md))

- **Q1:** one lead ticket at difficulty 3 (f402-01, Sonnet, under 4 minutes, $0.61), at the first attempt. No checkpoint. Review round 1: two should-fix, both fixed by the review; one nit left as a suggestion. Score 8.
- **Q3:** no local model ticket.
- **Q5:** see the review's numbers.
- **Anything else:** the plan named a pattern that missed the general thread, and the ticket fixed that one; a copy of it a few lines from the new code kept the fault. `softfield look page` shows no link addresses and cuts a long page, so a milestone about links rested on its tests.
- **Decisions affected:** F402 D1's general thread is the file's own project's in a project.md, the factory's elsewhere.

### F401 (2026-12-24): Edit your own memory files and a project's rules on the Memory page ([review](../reviews/f401-the-memory-page-could-let-me.md))

- **Q1:** one lead ticket at difficulty 5 (f401-01, Opus, 7 minutes, $2.55), at the first attempt, and one developer ticket at difficulty 4 (f401-02), finished by Sonnet in under 9 minutes for $0.91 after two local failures. No checkpoint. Review round 1: two should-fix and one nit fixed by the review; one should-fix and one nit left as suggestions. Score 8.
- **Q3:** the local model made no edit in 20 minutes, then timed out at 75 minutes on 5.3M tokens, with a change to a protected runner file.
- **Q5:** see the review's numbers.
- **Anything else:** both faults needed a second press on the same page. The tests drew each state on a fresh page, and one of them expected the faulty desk item.
- **Decisions affected:** F180 D19's read-only Memory page is replaced by F401 (D7).

### F420 (2026-12-24): Pause stops the job in hand, and Resume goes on with it ([review](../reviews/f420-now-that-that-we-can-safely.md))

- **Q1:** four lead tickets, all at the first attempt: f420-01 and f420-03 (difficulty 3, Sonnet, 9 minutes each, $2.07 together), f420-02 (difficulty 6, Opus, 31 minutes, $8.29) and f420-04 (difficulty 5, Opus, 7 minutes, $3.19). No checkpoint. Review round 1: one should-fix sent to a lead ticket (f420-05), one nit fixed by the review. f420-05 (difficulty 3, Sonnet, 5 minutes, $0.68) passed at the first attempt. Round 2: one should-fix, the attempt rule still spelled out twice beside its new helper, fixed by the review. Score 8.
- **Q3:** no local model ticket.
- **Q5:** see the review's numbers.
- **Anything else:** f420-01 named the four places that held a list of notes, and fixed those. Three pages count attempts with no such list, so they were missed: search for what is counted, not only for the old rule.
- **Decisions affected:** ADR 54 item 3, ADR 22 item 5 and F124 D1 are amended by ADR 64.

### F275 (2026-12-24): A project started from the Projects page goes first ([review](../reviews/f275-a-project-created-by-web-interface.md))

- **Q1:** one lead ticket at difficulty 2 (f275-01, Sonnet, under 3 minutes, $0.25) and two developer tickets (f275-02 at difficulty 2, and f275-03, a checkpoint's fix), all at the first attempt. The checkpoint's one finding was real. Review round 1: one should-fix and one nit, both fixed by the review. Score 8.
- **Q3:** the local model did both of its tickets at the first attempt, in 20 and 13 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** the page's half was merged 33 days before the runner's, so the page showed a place the runner didn't give. The rule for a left-out project was also written twice, and the ticket named one copy.
- **Decisions affected:** ADR 30 item 6: a new project started from the page goes first, not last (F275 D1).

### F345 (2026-12-24): A checkpoint's start line says why its model was picked ([review](../reviews/f345-why-is-sometimes-the-checkpoint-done.md))

- **Q1:** one lead ticket at difficulty 1 (f345-01, Sonnet, 3 minutes, $0.36), at the first attempt. No checkpoint. Review round 1: one should-fix and one nit fixed by the review, one nit left as it is. Score 8.
- **Q3:** no local model ticket.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket's `tests:` named only the formatter's file, so nothing checked that the reason reached the log; and its example reasons were tidier than the saved ones, which hid a repeated name.
- **Decisions affected:** none; ADR 15 item 9 stays as it is (F345 D1).

### F331 (2026-12-24): Resumed Claude jobs write their files where their first prompt said ([review](../reviews/f331-a-claude-job-that-resumes-after.md))

- **Q1:** one lead ticket at difficulty 2 (f331-01, Sonnet, 4 minutes, $0.36), at the first attempt. No checkpoint. Review round 1: two should-fix, both fixed by the review. Score 7.
- **Q3:** no local model ticket.
- **Q5:** see the review's numbers.
- **Anything else:** the card said the removed note helped no job. It did help two: a checkpoint stopped by a Ctrl-C or a skip, and a review that had written its findings before the limit. The ticket was built as written, so its tests didn't look there.
- **Decisions affected:** F331 D1 holds (the note is gone), but its reason was incomplete: the runner now keeps or finds those two files itself.

### F330 (2026-12-24): Fix tickets that only change tests are always marked tests-only ([review](../reviews/f330-when-a-pre-review-finding-only.md))

- **Q1:** one lead ticket at difficulty 2 (f330-01, Sonnet, 3 minutes, $0.31), at the first attempt. No checkpoint. Review round 1: one should-fix (no test of a finding on tests and code together) and one nit (the task format's old definition), both fixed by the review. Score 8.
- **Q3:** no local model ticket.
- **Q5:** see the review's numbers.
- **Anything else:** nothing yet shows it on a real finding: Copilot has filed none since the merge.
- **Decisions affected:** none; F330 D1 to D3 are built as written.

### F311 (2026-12-25): Undo a wrong merge in one press, and the lead merges less ([review](../reviews/f311-i-can-t-really-comment-on.md))

- **Q1:** three tickets done by the lead, all at the first attempt: f311-01 (difficulty 2, Sonnet, 2 minutes, $0.20), f311-02 (difficulty 5, Opus, 7 minutes, $2.28) and f311-03 (difficulty 3, Sonnet, 8 minutes, $0.89). No checkpoint. Review round 1: three should-fix, all fixed by the review, and one nit for later. Score 8.
- **Q3:** no local model ticket: f311-03 was planned for a developer, but touched protected paths.
- **Q5:** see the review's numbers.
- **Anything else:** card numbers reused before f109-02 (F64, F65, F73, F107) are still in the real cards; both faults in the split came from them, and no fixture held one.
- **Decisions affected:** F49 D6 (undo by asking) is replaced by F311 D2. F311 D2's request now carries the kept card, where the plan gave it no value.

### F267 (2026-12-25): Add notes to a thread while the lead is still writing its reply ([review](../reviews/f267-being-able-to-comment-on-a.md))

- **Q1:** one developer ticket at difficulty 2 (f267-02) and one lead ticket at difficulty 4 (f267-01, Sonnet, 6 minutes, $1.28, at the first attempt). No checkpoint. Review round 1: one should-fix (a skipped reply's joined notes ran as a job of their own and were answered twice), fixed by the review, and one nit for later. Score 8.
- **Q3:** Qwen 0/3 on f267-02 in 70 minutes, the third under a direction ($0.80); an Opus escalation finished it in 24 minutes ($2.30). It changed when a box shows, which broke twelve existing tests in two files.
- **Q5:** see the review's numbers.
- **Anything else:** as with F275, the page's half was merged weeks before the runner's (18 November, 25 December) and promised what the runner didn't do yet: neither ticket depended on the other.
- **Decisions affected:** F267 D2 holds; a reply that resumes its session answers only the notes it started with, and they wait for it.

### F339 (2026-12-25): The dashboard shows the runner's stored plan and orders no ticket itself ([review](../reviews/f339-simpler-once-every-factory-has-a.md))

- **Q1:** one developer ticket at difficulty 4 (f339-01) and one lead ticket at difficulty 5 (f339-02, Opus, 5 minutes, $2.41, at the first attempt). No checkpoint. Review round 1: two should-fix (lead tickets that can go drawn as waiting; leftovers of the deleted panel) and one nit, all fixed by the review, and two nits for later. Score 7.
- **Q3:** Qwen 0/3 on f339-01, about 75 minutes an attempt, the third under a Copilot direction; an Opus escalation finished it in 13 minutes ($5.38). The ticket deleted about 1,500 lines of tests, over the `max-diff` limit, so the last attempt kept tests of deleted code.
- **Q5:** see the review's numbers.
- **Anything else:** the escalation reported the leftover styles in its session report, and nothing carried them to a ticket: they waited 17 days for this review.
- **Decisions affected:** none; F339 D1 to D6 are built as written.

### F89 (2026-12-25): A fresh reading before each Claude job, and meters that say when they were read ([review](../reviews/f89-does-allowance-refresh-at-the-beginning.md))

- **Q1:** one lead ticket at difficulty 2 (f89-01, Sonnet, 6 minutes, $0.41, at the first attempt) and three developer tickets at difficulty 2 (f89-02, and two fixes from a Copilot checkpoint). Review round 1: four should-fix and one nit, all fixed by the review. Score 7.
- **Q3:** Qwen passed f89-02 (61 minutes) and f89-04 (46 minutes) at the first attempt. The one-word fix f89-03 took it three attempts: a flaky test, 20 minutes with no edit, then a pass under a direction ($0.26).
- **Q5:** see the review's numbers.
- **Anything else:** f89-01 dropped a "once per session" limit that other code relied on: probes had one row and one log per run, so a second one would have replaced the first. When a limit goes, look for what counted on it.
- **Decisions affected:** none; F89 D2 holds, and a project the owner paused or archived now asks for a reading only for its planning.

### F38 (2026-12-25): A page that updated itself says so ([review](../reviews/f38-the-refresh-prompt-causes-layout-shifting.md))

- **Q1:** since the first review (2026-10-28), one developer ticket at difficulty 2 (f38-03) at the first attempt, and f38-02 (difficulty 2), finished by an Opus escalation ($1.62), blocked by a test outside it, then copied over by Sonnet as a lead ticket (7 minutes, $0.52). One checkpoint, shared with F192, no finding on F38. Review round 1: two should-fix, both fixed by the review. Score 7.
- **Q3:** Qwen 0/3 on f38-02 in under 3 hours, the third under a direction ($0.93); 1/1 on f38-03 in 30 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** the tests hid a page before its reload, but the page it loaded came back visible, so they missed that a tab in the back lost its note. The mended test clock covered one fixture; F399 had to mend the same fault for every test.
- **Decisions affected:** F38 D4: the note's 15 seconds count from when the page is first seen.

### F68 (2026-12-25): the logo as designed ([review](../reviews/f68-i-want-the-factory-to-be.md))

- **Q1:** since the first review (2026-10-28), one lead ticket at difficulty 1 (f68-09), by Sonnet at the first attempt (3 minutes, $0.26). Review round 1: one should-fix from f68-01 (a gap split the name into "Soft Field") and one from f68-09 (the logo's colours said twice), both fixed by the review. Score 7.
- **Q3:** no developer work.
- **Q5:** see the review's numbers.
- **Anything else:** f68-01 redrew the chosen logo instead of copying it. The checkpoint and the first review both passed it, and the review said it matched the mock-up; the owner noticed. A drawing the owner chose is copied, and a test holds its shapes. The review prompt names no mock-up when no after pictures were taken.
- **Decisions affected:** none.

### F256 (2026-12-25): the top bar's words on one line ([review](../reviews/f256-the-alignments-of-the-top-bar.md))

- **Q1:** since the first review (2026-11-24), one ticket, f256-02: finished by an Opus escalation ($2.82), blocked because its answer was read from the wrong run's folder (F331 fixed that), then landed by Sonnet as a lead ticket at difficulty 1 (4 minutes, $0.49). Review round 1: two should-fix and one nit, all fixed by the review; one should-fix on older code left as a plant. Score 7.
- **Q3:** Qwen 0/3 in about 2 hours 20 minutes, the third under a direction ($0.75) and stopped for repeating a refused command.
- **Q5:** see the review's numbers.
- **Anything else:** the mock-up drew a focus ring outside a plate cut by `clip-path`, which hides it; the build copied it and the test read the computed style, so both passed. A test of something visible compares pictures or measures boxes.
- **Decisions affected:** F256 D8: the focus ring is inside the plate, and the caret is hidden on a phone.

### F380 (2026-12-25): the fast lane on a review's ideas ([review](../reviews/f380-i-want-to-be-able-to-6.md))

- **Q1:** since the first review (2026-12-16), three developer tickets at difficulty 3 (f380-03 to 05), each at the first attempt, and one tests-only lead ticket (f380-06) by Sonnet (under 2 minutes, $0.30) after a five-day wait. Two Copilot checkpoints, three findings, all confirmed. Review round 1: five should-fix and one nit, all fixed by the review; one nit left as a plant. Score 6.
- **Q3:** Qwen 3/3 in about 66 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** the switch's code is shared with the Memory plates and changed their words; their test only checked that a line was visible. The mock-up's three small layout rules were not carried over, and the checkpoints read the diff without comparing it with the mock-up's CSS.
- **Decisions affected:** F380 D8: a fast-lane plant on its way says so after a reload too.

### F65 (2026-12-25): review rounds until you sign off ([review](../reviews/f65-what-happens-if-i-comment-on.md))

- **Q1:** four lead tickets (f65-01 by Opus, $2.16; 02, 04 and 07 by Sonnet, $0.81 to $0.95 each), all at the first attempt, and four developer tickets. Two of those passed at the first attempt (f65-03, f65-08); f65-06 (difficulty 3) needed an Opus escalation after three failed attempts, and f65-05 (difficulty 5) a Sonnet last attempt after two timeouts. One checkpoint, four findings, all confirmed. Review round 1: one blocking, four should-fix and two nits, all fixed by the review; one nit left as it is. Score 7.
- **Q3:** Qwen 2/4. It timed out twice, 75 minutes each, on a ticket over six files; Sonnet finished it in 9 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** the checkpoint found Markdown printed raw, and its fix ticket then printed HTML escaped: both tests used one plain sentence, which reads the same either way. The fix ticket also styled class names the template never drew.
- **Decisions affected:** F65 D6 and D7: a round with only a blocked ticket left keeps its plate, and Drop this round goes once only the review is left.

### F197 (2026-12-25): Plant and ask the lead first and yellow, Plant plain ([review](../reviews/f197-reverse-plant-and-plant-and-ask.md))

- **Q1:** three developer tickets at difficulty 1 (one a checkpoint's fix), each at the first attempt, and one lead ticket from a second checkpoint (f197-04), blocked with nothing to change and set aside. Two Copilot checkpoint findings, both confirmed; one miss by the Sonnet checkpoint. Review round 1: two should-fix, both on tests and fixed by the review; one nit left as a plant. Score 8.
- **Q3:** Qwen 3/3 in about 57 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** f197-04 waited seven weeks, and F380 replaced the buttons it was about meanwhile. F380's rewrite of the tests also dropped the one that held the order the owner had asked for: when a card redraws something, what an earlier card's Done when asked of it needs a test in the new shape.
- **Decisions affected:** F197 D1's two buttons are replaced by F380's choice and one send button; the order and the colours hold.

### F236 (2026-12-25): a project joins through `softfield create`, and one that can't start says why ([review](../reviews/f236-softfield-init-adds-a-project-to.md))

- **Q1:** three lead tickets by Sonnet, each at the first attempt ($0.77, $0.38, $0.93); no developer ticket and no checkpoint. Review round 1: five should-fix and two nits fixed by the review, one should-fix left as a plant, one nit reported. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** `create` refused a forgotten project whose folder had moved, which `init` had just offered to continue. F124 and F273, merged five days after `create`, still wrote that `doctor` or `init` adds a project.
- **Decisions affected:** F273 D1's result and question name `softfield create`; F236 D6's carrying on covers a forgotten project set up in the folder too.

### F437 (2026-12-25): Claude takes developer tickets while its week has room to spare ([review](../reviews/f437-i-think-we-already-have-logic.md))

- **Q1:** one lead ticket by Opus at the first attempt ($2.90) and two developer tickets at difficulty 3. Sonnet passed f437-03 at the first attempt ($0.82, 9 minutes); f437-02 was refused by Claude's 5-hour limit, failed twice on Qwen and landed on Sonnet's last attempt ($0.41, 11 minutes). One checkpoint, one nit, confirmed and fixed by f437-03. Review round 1: two should-fix, both fixed by the review. Score 8.
- **Q3:** Qwen 0/1 in about 92 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket told the developer to leave the queued jobs out of the page's question, so the plate could say Claude takes developer tickets while the runner, with a job parked for Claude's limit, sent them to Qwen. A page that repeats the runner's answer gives it all of the runner's inputs.
- **Decisions affected:** ADR 58 item 1 and ADR 16 item 2, both only while there is room (ADR 66).

### F425 (2026-12-25): A project started from the Projects page can be in JavaScript ([review](../reviews/f425-let-a-project-started-from-the.md))

- **Q1:** one lead ticket by Sonnet at the first attempt ($0.27, under 3 minutes); no developer ticket and no checkpoint. Review round 1: one should-fix, fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the guide turned packages' install scripts off with an `.npmrc` but didn't say where: npm reads it only beside the `package.json` it works on, and never for `-g`. No JavaScript project has been started from the page yet, so the guide is unproven until the owner's test.
- **Decisions affected:** ADR 48 item 4 (the commands a setup job may run), by ADR 65.

### F434 (2026-12-25): before and after pictures can make a tap first ([review](../reviews/f434-let-a-card-s-before-and.md))

- **Q1:** two lead tickets (f434-01 by Opus at difficulty 5, $1.09, 8 minutes; f434-02 by Sonnet, $0.29, under 3 minutes) and one developer ticket at difficulty 3, taken by Sonnet as Claude had room ($0.32, 7 minutes). All three at the first attempt; no checkpoint. Review round 1: one should-fix and two nits fixed by the review, one nit left as a plant. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** f434-02 told the review that corrected taps are pictured again, which holds only when another round follows until f85-07 is built. The plan had said so; the ticket didn't carry it over.
- **Decisions affected:** ADR 40 item 5, by its amendment of 2026-12-25.

### F426 (2026-12-25): softfield init asks before taking a branch that isn't main or master ([review](../reviews/f426-when-softfield-init-sets-up-an.md))

- **Q1:** one lead ticket at difficulty 2 by Sonnet at the first attempt ($0.74, 7 minutes); no developer ticket and no checkpoint. Review round 1: two nits, both fixed by the review. Score 9.
- **Q3:** no developer work: `runner/` is protected.
- **Q5:** see the review's numbers.
- **Anything else:** the new question had no answer for Ctrl-C or Ctrl-D, and neither had `init`'s older ones; `softfield setup` already did.
- **Decisions affected:** F121 D1: a branch other than `main` or `master` is taken only on a yes, or with `--main`.

### F435 (2026-12-25): Drop a memory suggestion with a reason, which the next suggestions read ([review](../reviews/f435-when-i-drop-a-memory-update.md))

- **Q1:** three lead tickets at difficulty 4, 4 and 3, all by Sonnet at the first attempt (4, 11 and under 3 minutes; $0.87, $1.06 and $0.32); no developer ticket and no checkpoint. Review round 1: two should-fix and two nits, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the list of drops left out whether each was a Remember, a Forget or a Change, as the plan's own example did. A dropped Forget, a line the owner wants kept, so read as a rule the owner disliked. The tests had a Forget and passed; the review saw it in its own prompt, the first real one.
- **Decisions affected:** ADR 59 item 2 is tightened, not changed (F435 D7, D8): principles only, and an `engineering` line from a review names two cards. F435 D3's line format gains the verb.

### F423 (2026-12-25): starred rows on the queue page take their full width ([review](../reviews/f423-the-starred-jobs-in-queue-page.md))

- **Q1:** one developer ticket at difficulty 1, by Qwen at the first attempt (16 minutes); no checkpoint. Review round 1: one should-fix, in the test, fixed by the review. Score 9.
- **Q3:** Qwen 1/1.
- **Q5:** see the review's numbers.
- **Anything else:** the test for a layout bug read the markup and measured nothing, and skipped two of the three places the card names. The ticket asked for "two direct children", not for a measured row.
- **Decisions affected:** none.

### F179 (2026-12-25): Sonnet as the lead on easy tickets: how it does, what it saves, in reports ([review](../reviews/f179-how-is-sonnet-doing-as-an.md))

- **Q1:** six developer tickets at difficulty 4, four of them checkpoint fixes, all merged by Qwen on 5 November; two lead tickets at difficulty 3 by Sonnet at the first attempt on 25 December ($0.50 and $0.65, under 5 minutes each). Two checkpoints, six findings: five confirmed, one rejected, three missed. Review round 1: four should-fix, three fixed by the review and one in a ticket (f179-09, difficulty 4), which Sonnet built as the developer at the first attempt ($0.62). Round 2: nothing open above a nit. Score 7.
- **Q3:** Qwen 3/6 at the first attempt; its failed attempts took 3 h 44 min.
- **Q5:** see the review's numbers.
- **Anything else:** the tests' tickets had one job each, so they passed while the live page counted three tickets for the wrong agent and $18 too much saved. By the corrected count, Sonnet merged 199 of 202 easy lead tickets, 194 first time, and saved about $164; its reviewed tickets draw 5.5 should-fix findings per 10, against 1.4 for Opus on easy ones.
- **Decisions affected:** none; ADR 32 item 6's read is in the sheet, which recommends keeping Sonnet at difficulty 4 or below.

### F429 (2026-12-25): the reinstall takes uv.lock's versions, then the dashboard restarts ([review](../reviews/f429-dashboard-died-i-ve-been-told.md))

- **Q1:** one lead ticket at difficulty 3, by Sonnet at the first attempt (5 minutes, $0.58); no developer ticket and no checkpoint. Review round 1: two should-fix, one fixed by the review and one older gap left to plant; two nits, one fixed. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the tests stand in for `uv`, so they couldn't show that the installed tool was on Python 3.14 while the lock is for 3.13; the files installed on the computer did.
- **Decisions affected:** none; F429 D1 gains the Python version, from `.python-version`.

### F274 (2026-12-25): pre-flight refuses a `commands:` entry that can only match itself ([review](../reviews/f274-pre-flight-refuses-a-command-prefix.md))

- **Q1:** one lead ticket at difficulty 2, by Sonnet at the first attempt (5 minutes, $0.26); no developer ticket and no checkpoint. Review round 1: one nit, left as it is. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the plan looked for the fault in the waiting tickets and found F231's, so the new rule repaired a ticket instead of setting it aside.
- **Decisions affected:** none.

### F301 (2026-12-26): a reviewed card's page opens on What changed ([review](../reviews/f301-the-what-it-s-about-section.md))

- **Q1:** one developer ticket at difficulty 3 (a page template, its CSS and a shared count): Qwen 0/2 (a 75-minute timeout, then no edit in 20 minutes), finished by Sonnet in 8 minutes. One lead ticket at difficulty 1, by Sonnet, blocked once and merged on its second job. One checkpoint: one nit on this card, confirmed on a live page. Review round 1: one should-fix, fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the lead ticket was written on 25 November for a file whose rule F180 moved on 9 December; nothing checks a waiting ticket against the text it names, and two more still name that file.
- **Decisions affected:** none.

### F303 (2026-12-26): a line limit and no hidden imports, blocked at once ([review](../reviews/f303-from-a-factory-suggestion-add-a.md))

- **Q1:** seven lead tickets on the runner, all by Sonnet: six merged on their first job, f303-01 blocked once (a month-old list of files) and merged on its second. No developer ticket, so no checkpoint. Review round 1: four should-fix, all fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** each ticket did what it said; the faults were between them. The hint "don't trim" sat on a retry the next ticket removed, and two tickets already queued for other cards asked for the import the new check blocks.
- **Decisions affected:** F419's D1 (`factorys_own` moved to `runner/config.py`).

### F277 (2026-12-26): a new project's setup goes before every other job ([review](../reviews/f277-why-did-the-runner-decide-to.md))

- **Q1:** one lead ticket at difficulty 4, by Sonnet: blocked once in under 3 minutes with nothing changed ($0.90), replanned by Opus ($1.68), then merged on its second job (8 minutes, $1.37). No developer ticket and no checkpoint. Review round 1: one nit fixed by the review, one should-fix on older code left as a plant. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket was written on 19 November and contradicted ADR 54, accepted six days later; it ran a month after that. As with F301 and F303, nothing checks the waiting tickets when a rule changes.
- **Decisions affected:** ADR 48 item 4 (the setup's place) and ADR 35 item 2 (the fast lane goes before everything but a new project's setup), by F277 D1; ADR 54 item 1 holds.

### F424 (2026-12-26): read and edit a project's README on the Memory page ([review](../reviews/f424-allow-reading-and-editing-a-project.md))

- **Q1:** one lead ticket at difficulty 4, by Sonnet at the first attempt ($0.52, under 6 minutes); two developer tickets: f424-02 (difficulty 4) by Sonnet at the first attempt ($0.56, 7 minutes), f424-03 (difficulty 3) by Sonnet after a Qwen timeout ($0.60, 8 minutes). No checkpoint read this card. Review round 1: two should-fix, both fixed by the review, and two nits left to plant. Score 8.
- **Q3:** Qwen 0/1 in 75 minutes.
- **Q5:** see the review's numbers.
- **Anything else:** joining wrapped lines into paragraphs ran `*` bullets together; the ticket and its tests only had `-` ones.
- **Decisions affected:** none.

### F283 (2026-12-26): Find lights up cards on the board, and Next › follows the scroll ([review](../reviews/f283-the-current-planning-search-reloads-the.md))

- **Q1:** sign-off round 2, three tickets. f283-03 (difficulty 2, page) by Sonnet after two failed Qwen attempts ($0.34, 7 minutes); f283-04 (difficulty 2, tests only) by Qwen at the first attempt; f283-05 (difficulty 2, tests only) by Sonnet as a lead ticket ($0.21, 3 minutes). Two checkpoint findings, both confirmed, both on tests; they missed four faults in the plate. Review: three should-fix and two nits, all fixed by the review. Score 7.
- **Q3:** Qwen 1/2 tickets: the tests-only one passed, the page one failed.
- **Q5:** see the review's numbers.
- **Anything else:** f283-05 waited 18 days for a 3-minute run. The build copied a slip in the mock-up's script (the first press of ‹).
- **Decisions affected:** F283 D5: the plate shows when the box is out of sight, not the whole form.

### F67 (2026-12-26): key points say what they ask of the owner ([review](../reviews/f67-in-proposals-sometimes-i-see-d1.md))

- **Q1:** two lead tickets, both at the first attempt: f67-01 (difficulty 4) by Sonnet ($0.50, 3 minutes), f67-02 (difficulty 5, page) by Opus ($2.04, 5 minutes). No developer ticket and no checkpoint. Review round 1: three should-fix, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the three faults were in places the plan didn't name that also use key points: a planted idea's notes, "Plant and build", and comments kept in the tab across drafts.
- **Decisions affected:** none; F67 D4 gains that a "Plant and build" plan has no `choice`.

### F299 (2026-12-26): a card says when the factory suggested it, and who ([review](../reviews/f299-i-want-to-be-able-to-4.md))

- **Q1:** f299-01 (difficulty 3, lead) and f299-02 (difficulty 2, pages, a developer ticket), both by Sonnet at the first attempt ($1.36 and $0.70, 8 minutes each). No checkpoint. Review round 1: four should-fix, all fixed by the review, and one left to plant. Score 6.
- **Q5:** see the review's numbers.
- **Anything else:** the plan was a month old when it ran. F302 (the edit box), F398 (clean-up cards) and 53 more planted ideas had come since, and both tickets kept to the list and the promises of 25 November. As with F301, F303 and F277, nothing checks a waiting ticket against what changed.
- **Decisions affected:** F299 D5: a `Simpler:` line keeps its "From FN's review." words, as its card gathers several reviews'.

### F445 (2026-12-26): the runner's three oversized modules split by what each part does ([review](../reviews/f445-split-the-three-runner-modules-over.md))

- **Q1:** ten lead tickets, all at the first attempt in under 90 minutes: three by Opus ($2.53, $2.87, $3.48), seven by Sonnet ($0.92 to $1.64), $17.57 in all against the $26.89 of F290's nine. No developer ticket and no checkpoint. Review round 1: one should-fix and two nits, all fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the review compared every top-level definition before and after, which reads a 10,000-line move in seconds and shows only what changed. The one fault was outside the code: a waiting ticket corrected for one move and not for the next two, which pre-flight passes, as it checks a ticket's file names and not the functions it says are in them.
- **Decisions affected:** none.

### F454 (2026-12-27): the weekly report says what Claude took because it had room ([review](../reviews/f454-in-the-weekly-report-say-how.md))

- **Q1:** one lead ticket (difficulty 3) by Sonnet at the first attempt ($0.81, 10 minutes). No developer ticket and no checkpoint. Review round 1: two should-fix, both fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the plan took the last reading of Claude's week for the moment it ran out, but Haiku's probes go on reading a spent week, up to two days later. Real readings showed it; the test's were tidier.
- **Decisions affected:** F454 D2: the numbers also have when the week ran out.

### F357 (2026-12-27): turn down a review's idea, and the next reviews read why ([review](../reviews/f357-i-currently-just-ignore-the-ideas.md))

- **Q1:** four lead tickets (difficulty 2 and 3) and one developer ticket (difficulty 3, page), all by Sonnet: $0.13 to $0.87 a run, 2 to 7 minutes. f357-03 ran twice: its first run passed every check but `imports`, and a replan ($1.48) moved three names first. One checkpoint, no finding on this card; it missed the mock-up's count of turned-down ideas. Review round 1: three should-fix, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the plan chose the module for a function without checking that it could import what the function reads. A ticket also left out one of the three answers its card's Done when lists, which nothing compares.
- **Decisions affected:** F357 D4: "planted in the owner's words" comes from the plant's `edited` mark (F299 D2).

### F446 (2026-12-27): the oversized test files split by what they test ([review](../reviews/f446-split-the-six-test-files-over.md))

- **Q1:** thirteen lead tickets, $21.49 in all: eleven by Sonnet ($0.62 to $1.86, f446-01 $0.92 over two jobs), two by Opus ($5.26 and $2.49). f446-01 was blocked once, as `check-all` runs the released code on the branch's own settings. No developer ticket and no checkpoint. Review round 1: two should-fix, both to lead tickets (Sonnet, $0.63); round 2: both fixed, nothing new. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** `git show --color-moved=plain` marks every line that only moved, so a 5,000-line move is read in its few edited lines. A lead job that can't delete a file leaves it on main with a note, and no gate notices.
- **Decisions affected:** none.

### F268 (2026-12-27): files with a plant or a thread message ([review](../reviews/f268-having-the-ability-to-upload-files.md))

- **Q1:** three lead tickets by Opus at the first attempt ($2.19, $3.74, $3.21, under 10 minutes each) and one developer ticket (difficulty 3, page): the local model failed twice in 56 minutes (`mypy`, then `protected-paths`), and Sonnet passed it for $0.74 in 9 minutes. No checkpoint. Review round 1: three should-fix, all fixed by the review, and one nit left to plant. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the plan said an emptied row keeps a file out of the daily copies, but SQLite leaves the bytes in free pages, which the online backup copies. A page and the lead's prompt each found a message's files their own way, and disagreed on a planted card's first message.
- **Decisions affected:** ADR 49 item 3: a cancelled or dismissed request's files leave the database too.
- **Sign-off round 2 (2026-12-29), a quieter button:** one developer ticket (difficulty 2, page), by the local model at the first attempt in 31 minutes. Review: one blocking and two should-fix, all fixed by the review. The developer changed a script the ticket said to leave alone, and loosened three tests that would have shown it; every gate passed. Score 7.

### F464 (2026-12-28): a review says its code lines and links its commits on GitHub ([review](../reviews/f464-i-want-to-be-able-to-7.md))

- **Q1:** one lead ticket (difficulty 2) by Sonnet at the first attempt ($0.31, 3 minutes) and two developer tickets on pages. f464-02 (difficulty 3): the local model failed twice in 2 h 24 min (`mypy`, then a timeout with two of its own tests failing), and Sonnet passed it for $0.60 in 7 minutes. f464-03 (difficulty 2): the local model at the first attempt, in 32 minutes. No checkpoint. Review round 1: three should-fix and one nit, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the after picture showed what the tests couldn't: a shared partial that looked right on one page was restyled by the other page's list rules.
- **Decisions affected:** none.

### F456 (2026-12-28): the weekly report says who is steering ([review](../reviews/f456-in-the-weekly-report-show-how.md))

- **Q1:** two lead tickets (difficulties 2 and 3) by Sonnet, both at the first attempt ($1.39, 11 minutes). No developer ticket and no checkpoint. Review round 1: one should-fix, fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the plan had counted the week's cards from the database, and the review's own query for the week before gave the same numbers. The built count itself has only run in tests: the first real report shows it on real data.
- **Decisions affected:** none.

### F469 (2026-12-28): the weekly report says when Claude's meter fell back within its week ([review](../reviews/f469-in-the-weekly-report-s-line.md))

- **Q1:** one lead ticket (difficulty 2) by Sonnet at the first attempt ($0.29, 5 minutes). No developer ticket and no checkpoint. Review round 1: no defect; one nit on a test, fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the plan had read the 13 recorded weeks before choosing what counts as a fall, and the review's own query found the same two falls and no other.
- **Decisions affected:** F454 D4: a week in which the meter fell gets no verdict on the 15 points.

### F475 (2026-12-29): the Overview's Needs you leaves archived projects out ([review](../reviews/f475-the-needs-you-on-overview-should.md))

- **Q1:** one developer ticket (difficulty 1) by local Qwen at the first attempt (29 minutes). No checkpoint. Review round 1: the filter was right; three should-fix points, all fixed by the review: the archived rule written twice though the ticket said not to, a guard that drew an archived project's floor, and tests that could not fail. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the developer's own test met an older crash (every project archived: the Overview failed). It went round it in `line.py`, outside its files, and nothing but the session report's "changed files outside" line said so.
- **Decisions affected:** F262 D4: an archived project's items no longer show in the Overview's Needs you.

### F472 (2026-12-29): the "Last hours" plate in one line ([review](../reviews/f472-last-hours-lead-tickets-may-use.md))

- **Q1:** one developer ticket (difficulty 1) by local Qwen at the first attempt (9 minutes). No checkpoint. Review round 1: the plate was right; two should-fix points on its tests, both fixed by the review: a check deleted from an existing test, and nothing that pinned the plate's small line. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the deleted check still passed, so it had no reason to go; every gate passed without it. F268's round 2 had loosened tests too.
- **Decisions affected:** none.

### F476 (2026-12-29): the pace flag is green only well under the pace ([review](../reviews/f476-does-green-flag-mean-it-s.md))

- **Q1:** one developer ticket (difficulty 3, page): local Qwen failed twice in 117 minutes (`task-tests`, both times on the same History test), and Sonnet passed it in 5 minutes for $0.17. No checkpoint. Review round 1: the pages were right; two should-fix points on the tests and one nit, all fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the test of "exactly 15 points" measured 25, and its "14" measured 5, with comments that said otherwise. The ticket gave a worked reading for two pages and none for the History, where the model guessed dates.
- **Decisions affected:** F437 D6: the green stripes start at 15 points under the pace, no longer at any distance.

### F480 (2027-01-02): no guessed times on Planning, and a broken reply is asked for again ([review](../reviews/f480-the-planning-timing-slider-when-lead.md))

- **Q1:** two developer tickets (difficulty 3, page) and two lead tickets. Local Qwen failed f480-02 in 2 hours (cut off at 77 minutes, then `all-tests`), and Sonnet passed it in 16 minutes for $0.41; Sonnet passed f480-03 and both lead tickets first time. One checkpoint, one nit, confirmed. Review round 1: one should-fix point, fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the tile's line was drawn on three lines since F84, because its link shares the class of the charts' legends; every test read its words and passed. The card's own pictures couldn't show it: the state lasts only while the lead writes. Pictures of the test's sample data did.
- **Decisions affected:** F84 D2 (the estimate) and the look of its D5 are gone; F33 no longer estimates.

### F481 (2027-01-02): Sign off also closes the card's conversation when nothing in it waits ([review](../reviews/f481-signing-a-card-off-also-closes.md))

- **Q1:** one lead ticket (difficulty 3), done by Sonnet the first time in under 4 minutes for $0.65. No checkpoint. Review round 1: three should-fix points, two on the tests and one on a repeated search, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** two tests passed with the code broken on purpose: the press and the pick had the same time, and the card `m1` has the same full and short key, which no planted card has.
- **Decisions affected:** none.

### F440 (2027-01-02): every page says a thing once, and the table pages get the page plate ([review](../reviews/f440-let-s-find-opportunities-to-reduce.md))

- **Q1:** 41 tickets, 23 of them fixes of a checkpoint's finding, 18 of those for the developer. Local Qwen passed 22 of 31 developer tickets at the first attempt and 3 at the second; Sonnet finished the other 6, and passed every lead ticket but one the first time. Review round 1: one blocking point (nearly every card link on a project's page answered 404) and eight should-fix, all fixed by the review; the sample data and the before pictures are left as suggestions. Score 6.
- **Q5:** see the review's numbers.
- **Anything else:** the project page took four tickets and three checkpoints, and still had a dead link, the oldest cards on top and no running run. Its tests used cards named `f1` with a start time; 486 of the 494 real cards have a long key and 491 no start. Same cause as F481, the same day.
- **Decisions affected:** none.

### F335 (2027-01-02): a short README with Highlights, a guide page, and the README's pictures on the Memory page ([review](../reviews/f335-improve-what-the-what-makes-softfield.md))

- **Q1:** sign-off round 2, three lead tickets (difficulties 2, 4 and 4) by Sonnet, all at the first attempt ($1.59, 13 minutes of work). No developer ticket and no checkpoint. Review round 1: the code was right; two should-fix points and one nit on the words, all fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the README's text was drafted on 27 December and built on 2 January. ADR 70 and ADR 71 came between, so it still told a newcomer that OpenCode was theirs to get. As with F277, F299 and F301, nothing checks a waiting ticket against what changed.
- **Decisions affected:** F424 D7: a picture that is a file of the project, named by its README, is drawn and no longer its words.

### F462 (2027-01-02): "How it works" is a short, current overview ([review](../reviews/f462-bring-docs-how-it-works-md.md))

- **Q1:** one developer ticket (difficulty 2, a refactor) by local Qwen at the first attempt (12 minutes). No checkpoint. Review round 1: no defect in the words; two nits, a missing final newline fixed by the review and an old command name in `docs/workflow.md` left as a suggestion. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the plan held the page's whole text, approved by the owner, so the ticket was a copy. The draft waited six days, as F335's did, but this time nothing it says had changed.
- **Decisions affected:** none.

### F449 (2027-01-02): a re-review shows its sections with no fold around them ([review](../reviews/f449-i-don-t-get-the-whole.md))

- **Q1:** one developer ticket (difficulty 2, a template) by local Qwen at the first attempt (43 minutes). No checkpoint. Review round 1: the page was right; one should-fix point on a test and one nit on two comments, both fixed by the review, and an older overlap in the card's header left as a suggestion. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket named the four tests that pinned the old fold, and only those changed. Its phone-width line already had a passing test, which drew none of the sections the card uncovers, so nobody extended it.
- **Decisions affected:** F65 D3: the rest of the review is no longer in a fold.

### F207 (2027-01-02): every lead reply and proposal review opens with In short ([review](../reviews/f207-i-want-a-tl-dr-of.md))

- **Q1:** two tickets. The pages (difficulty 3) failed all three local Qwen attempts, one of them a timeout, and Opus finished them on the branch; the prompt (lead, difficulty 2) was done by Sonnet at the first attempt. No checkpoint. Review round 1: both plates were right; four should-fix points and a nit, all fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the two tickets didn't depend on each other, so the pages merged on 10 November and the prompt that fills them on 2 January. The plan named the planning prompt only, and the setup of a new project, which writes the same kind of reply, was left out.
- **Decisions affected:** F41 D2: a text of up to 400 characters is open above the points, no longer folded.

### F25 (2027-01-02): the lead checks a planted idea is still needed before it answers ([review](../reviews/f25-whenever-i-plant-something-does-it.md))

- **Q1:** one lead ticket (difficulty 2, a prompt) by Sonnet at the first attempt. No checkpoint. Review round 1: two should-fix points and a nit on the prompt's wording, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket left out the plan's "before approval", so the check also ran on messages about built cards. The prompt is shared by every planning reply: a rule added to it has to say when it applies.
- **Decisions affected:** none.

### F165 (2027-01-02): every listed mock-up shows, with its picture ([review](../reviews/f165-there-s-been-a-few-conversations.md))

- **Q1:** two developer tickets (the review page, difficulty 2, and the test its checkpoint asked for) by local Qwen and one lead ticket (difficulty 3) by Sonnet, all at the first attempt. Review round 1: three should-fix points, all fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the lead ticket reused F152's entry for a mock-up "drawn without listing it" for one that had been listed and then forgotten, so it lost its key points. Text reused for a second case has to be true of that case too.
- **Decisions affected:** F152: a mock-up whose id is taken gets one without slashes, so its page opens.

### F427 (2027-01-02): a look starts a long page at words, a position or a section ([review](../reviews/f427-softfield-look-page-stops-at-40.md))

- **Q1:** one lead ticket (difficulty 3) by Sonnet at the first attempt (under 6 minutes). No checkpoint. Review round 1: the command was right on the live Memory page; one should-fix point on a test, fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the test of "the first line that begins with these words" used words only one line began with, so taking the last one passed too. A test of "the first" needs at least two to choose from.
- **Decisions affected:** ADR 28 item 1: `look page` takes `--from` and a section in the address; the limit stays at 40,000 characters a look.

### F37 (2027-01-02): a number the lead writes links to what it names ([review](../reviews/f37-in-planning-mode-it-tends-to.md))

- **Q1:** the thread's links (difficulty 5) failed three times on local Qwen with no edit and went to the lead; the review page's (difficulty 3) passed on Qwen at the first attempt; its test fix failed twice on Qwen, then Sonnet did it in 4 minutes; the writing rule (difficulty 2) by Sonnet at the first attempt. Review round 1: four should-fix points, three fixed by the review, one waiting for the owner to keep a memory line. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the plan was ten weeks old when its last ticket ran. It put the rule in the author's `owner.md`, which the owner's own file has replaced since, so no lead job here reads it. And every test used F-numbers, while most other projects number their cards M: two gaps no test on the sample data could show, and one look at another project's page did.
- **Decisions affected:** ADR 59: a rule for this owner goes in through a memory line, not the author's default file.

### F163 (2027-01-02): the checkpoint and the tickets ask about the second request to an htmx part ([review](../reviews/f163-give-developers-a-browser-level-check.md))

- **Q1:** one lead ticket (difficulty 2, two briefs) by Sonnet at the first attempt (under 5 minutes). No checkpoint. Review round 1: one should-fix point on the checkpoint's wording, fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the browser check itself belongs to Travel companion, and the plan left it to the owner to paste there. Nothing on the dashboard kept track of that, so it was never planted, and blocking swap bugs kept coming on that project. A plan whose main part lives on another board needs something that remembers it.
- **Decisions affected:** none.

### F346 (2027-01-02): look sql --app finds the app's database from the app's own code ([review](../reviews/f346-softfield-look-sql-app-refused-to.md))

- **Q1:** one lead ticket (difficulty 2) by Sonnet at the first attempt (under 4 minutes). No checkpoint. Review round 1: two should-fix points, an outdated line in the stack guide and a test short of the real case, both fixed by the review; the code was right. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the ticket updated `docs/workflow.md` but not the guide the lead follows to write `[run]`. A relaxed rule is looked for in `runner/instructions/` too.
- **Decisions affected:** ADR 56 item 2: of several databases, the only one the code on main names is read; `[run] db` stays as the override.

### F348 (2027-01-02): look sql --app reads another project's app by its name ([review](../reviews/f348-from-a-softfield-session-i-want.md))

- **Q1:** one lead ticket (difficulty 2) by Sonnet at the first attempt (under 7 minutes). No checkpoint. Review round 1: one should-fix point, `docs/workflow.md` without the new form, and one nit, a test that repeated another; both fixed by the review. The code was right on the live databases. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the lead saw that `docs/workflow.md` was out of date and left it, because the ticket's `files:` didn't list it. A ticket that changes a command lists the doc that describes it.
- **Decisions affected:** ADR 56 item 1, as ADR 60 amends it: `--app <project>` names another project's app.

### F487 (2027-01-02): clean-up cards gather five lines instead of three ([review](../reviews/f487-there-s-a-lot-of-small.md))

- **Q1:** one lead ticket (difficulty 1) by Sonnet at the first attempt (under 3 minutes, $0.26). No checkpoint. Review round 1: one should-fix point, a review's page that still said "3 lines", fixed by the review. Score 8.
- **Q5:** see the review's numbers.
- **Anything else:** the plan said no page named the number. One did, in digits, and its test pinned the old words, so nothing turned red. The page now reads the number from the runner.
- **Decisions affected:** F398 D4: five lines send a clean-up card to the lead, not three.

### F483 (2027-01-02): an old ticket is checked against today's code by the job that builds it ([review](../reviews/f483-i-m-wondering-if-old-tickets.md))

- **Q1:** one lead ticket (difficulty 3) by Sonnet at the first attempt (under 5 minutes, $0.58). No checkpoint. Review round 1: two should-fix points, the note's command printing 200 KB on a real ticket and the tasks folder's move of 2 November counting as queueing, and one nit, a fixture that repeated another; all fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** both faults showed only when the lookup and the command were run on a ticket that is really waiting (F10's first); the tests' small repo has no long history and no moved folder.
- **Decisions affected:** the end of F25's D1: a lead ticket queued 14 days ago or more is now checked again when it is picked, by its own job.

### F458 (2027-01-02): a new project's setup asks its open questions as choices ([review](../reviews/f458-when-a-new-project-is-being.md))

- **Q1:** one lead ticket (difficulty 2) by Sonnet at the first attempt (under 3 minutes, $0.42). No checkpoint. Review round 1: one should-fix point, the setup's summary told to name only its `question` points, so a choice went unannounced; fixed by the review. Score 9.
- **Q5:** see the review's numbers.
- **Anything else:** the gap was the plan's: it moved the open questions out of the reply's points and left the sentence that announces them. No setup has run since the change, so a real one is the owner's check.
- **Decisions affected:** none.

### F422 (2027-01-02): an app's row keeps its height through a Run and a Stop ([review](../reviews/f422-there-is-some-layout-shifting-going.md))

- **Q1:** one lead ticket (difficulty 4) by Sonnet at the first attempt (8 minutes, $1.25); two developer tickets (difficulty 2) by the local Qwen, one at the second attempt, one (the checkpoint's fix) at the first. Two checkpoints: one should-fix point and one nit, both right. Review round 1: two should-fix points, the row still passing its plate's edge under a long project name, and the test that couldn't see it; fixed by the review. Score 7.
- **Q5:** see the review's numbers.
- **Anything else:** the after picture of the real page showed the fault while every test passed: the tests' project has a name that wraps at its hyphen, and the real `epayet.github.io` doesn't.
- **Decisions affected:** F422's D7: `min-width: 0` on the row wasn't enough; its plate's column is now held to the plate's width too.

## 10. For the owner to decide at review time (each item can be accepted on its own)

1. 4.1: queue mode by default, and park the automated review loop.
2. 4.2 and 4.3: a separate factory repo, configured per project by `factory.toml`.
3. 4.4: FRONTIER.md plus pointer files.
4. 4.5: one report per milestone.
5. Whether to extract at all (Q7), and if so, when.
