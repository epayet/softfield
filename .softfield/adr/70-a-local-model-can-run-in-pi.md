# ADR 70: A local model can run in pi, and knows how much it can hold

- **Status:** Accepted (by the owner, 2026-12-30)
- **Date:** 2026-12-30
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 14](14-developers-and-agents.md)'s list of harnesses, and F338 D2's stop for an attempt that lost what it read.
- **Evidence:** the night's bench of 2026-12-29 (`.softfield/var/bench/`) and the attempts since 1 November.

## Context
- A local model holds about 131,000 tokens here. OpenCode summarises a conversation before it is full, but only when it is told the size, and the factory never told it. Past the end, LM Studio drops the start of the conversation: the ticket and what was read.
- 26 of 183 of Qwen3.6's attempts since 1 November went that far; of the 24 whose result is known, 2 passed. F338's stop only cut them short.
- The newer Qwen4 35B A3B thinks at levels (off to extra high). In OpenCode it spent its attempts thinking. In pi, a smaller program with a shorter prompt, it did better than Qwen3.6 on finished tickets, two tries at most:

| Ticket | Qwen4 in pi | Qwen3.6 in OpenCode |
|---|---|---|
| f440-12 | 1st try, 27 min | 1st try, 33 min |
| f440-19 | 1st try, 24 min | 1st try, 29 min |
| f476-01 | 2nd try, 46 min | failed, 117 min |
| f440-08 | 2nd try, 29 min | failed, 70 min |
| f471-01 | 1st try, 54 min | failed, 96 min |
| f440-10 | 1st try, 56 min | failed, 61 min |

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **pi is a second program for a developer, beside OpenCode:** `harness = "pi"` under an agent in the machine's settings. pi has no permissions of its own, so the factory loads its own extension in every run: the same commands as in OpenCode and no other, no file outside the repo, no write in `.git`. The project's allowed commands stay in one place, its `.softfield/opencode.json`. A run is watched, timed, stopped and judged by the same rules.
2. **How hard a local model thinks is set per agent:** `effort`, from `off` to `xhigh`, in OpenCode and in pi.
3. **The program is told how much the model can hold:** the size LM Studio loaded it with, asked before every attempt and never written in a file, so the owner's settings in LM Studio stay the only ones. OpenCode and pi then summarise the conversation in time.
4. ⚑ **A summary isn't a loss:** the stop for an attempt that lost what it read starts counting again after one.

## Alternatives turned down
- **pi in OpenCode's place:** one program less to keep. OpenCode stays because Qwen3.6 has months of results in it, and going back has to be one setting.
- **The size written in a settings file:** it would be wrong the day the owner changes it in LM Studio.

## Consequences
- Two programs to keep working. The tests play a conversation to pi's extension, so a change in what the factory reads shows; a change in pi itself shows only in a real run.
- pi reads a model's settings from a folder of the factory's own (`~/.local/state/softfield/pi`), never the owner's `~/.pi`.
- A summary costs a few minutes on a local model and may drop a detail. It keeps the ticket, which running out did not.
