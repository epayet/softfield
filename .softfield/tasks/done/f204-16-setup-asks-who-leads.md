---
id: f204-16-setup-asks-who-leads
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 5
depends_on: [f204-15-an-agents-thinking-effort]
files:
  - runner/setup.py
  - runner/cli.py
  - runner/templates/factory.toml
  - README.md
tests:
  - tests/runner/test_setup.py
---

### Goal
`softfield setup` asks which Claude model leads, how hard it thinks, and which model writes the code, instead of choosing Opus and Sonnet without a word.

### Context
Read D14, D15 and "Follow-up of 2026-12-25" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- `machine_answers`, `machine_settings`, `present_answers` and `write_again` in `runner/setup.py` hold the questions and the file; `_setup` in `runner/cli.py` holds the flags.
- The lead's jobs are the roles `planner`, `review`, `lead-ticket`, `escalation` and `narrative`. `last-attempt` and `checkpoint` aren't asked about: D15 says who takes them.
- The effort belongs to the agent (`effort` under `[agents.…]`, from f204-15), so when one model leads and writes the code, it thinks as hard in both.
- `--developer claude` exists already and means Sonnet: it keeps working.

### Done when
- setup asks, in this order: who leads (Opus, the default, or Sonnet), how hard the lead thinks, who writes the code, then the opinions and the copies as today
- the effort question offers Claude Code's own choice (the default, which writes no `effort`), then low, medium, high, xhigh and max; it says that more effort uses more of Claude's allowance
- "who writes the code" offers Sonnet (the default), Opus, then each local model found, which still hands over to Claude when it fails
- when the same Claude model leads and writes the code, setup's closing words say the effort applies to both
- Enter at every question writes the same settings as today
- the roles written are D15's, and no role names one agent twice
- flags answer each new question: `--lead opus|sonnet`, `--effort <level>` (`default` for Claude Code's own choice), `--developer sonnet|opus|local`
- with no terminal, a missing `--lead` or `--effort` takes its default, so today's commands keep working; the other flags are required as today
- `softfield setup --again` has the present lead, effort and developer as its defaults, and Enter at each keeps them; a lead or developer of your own that setup doesn't offer is listed among the values not carried over
- setup ends by saying who leads, at which effort, and who writes the code
- README, "Install": the count of questions and the table match, each new row saying how to change it later; every other text that says "three questions" is corrected
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
