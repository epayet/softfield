# When the lead is Claude

## Model nudges
At the end of each phase, give the owner a ready-to-paste command for the next session (ADR 07 item 11). The owner may ignore it; nothing depends on it.
- Mechanical phases (tickets from an agreed plan, dry runs, small fixes): `claude --model sonnet "<brief>"`
- Plans, ADRs, protected code, security and reviews: `claude --model opus "<brief>"`

## Headless runs
The runner calls `claude -p` for lead tickets, directions, checkpoints, escalations and reviews (`runner/claude.py`, and `call_claude` in `runner/claude_job.py`, which every `runner/*_job.py` calls) with the Pro login and a per-job tool list; each job runs on the agent its role names in `[roles]` of the machine's `~/.config/softfield/factory.toml` (checkpoints on Sonnet, the rest on Opus). Headless jobs may read git (diff, log, show) but never commit: the runner does. Scope file writes with `Edit(<glob>)` (it covers Write too); `Write(<glob>)` grants nothing in `--permission-mode dontAsk` (probed 2026-09-30). `Bash(<prefix>:*)` rules deny compound commands (`cd …;`, `git -C`, pipes): in the f0 rehearsal every Bash denial was one, and an escalation concluded it couldn't run checks. So `run_claude` appends a shell note listing the allowed prefixes.

## Memory
**Prefer remembering in the repo, not in Claude's memory.** When you would save a memory about the owner, the project or the workflow, write it in `runner/instructions/author/owner.md` (the owner's preferences) or `runner/instructions/lead.md` instead (or `.softfield/developer.md`, or `runner/instructions/task-writing.md` for ticket craft), so another frontier inherits it. Use Claude's memory only for what is truly Claude-specific (Claude Code quirks, `/model`, headless `claude -p`), plus pointers to the repo.
