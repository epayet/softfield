---
id: f294-02-size-by-spread
milestone: f294-this-was-a-suggestion-card-is
agent: lead
difficulty: 1
commands: [rm .softfield/cards/f294-plan-tail.tmp]
depends_on: []
files:
  - runner/instructions/author/known-range.md
tests:
  - tests/runner/test_config.py
---

### Goal
`known-range.md` records how Qwen did on developer tickets since 1 Nov, by attempt and difficulty, and why the last attempt now goes to Sonnet.

### Context
Read "What we know" (both reads) in `.softfield/cards/f294-this-was-a-suggestion-card-is.md` and ADR 58 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md`. Then read the last entries of `runner/instructions/author/known-range.md` for the form.

### Done when
- `known-range.md` has one F294 line, among its other lines, giving Qwen's 213 tickets since 1 Nov split by attempt for difficulty 1–3 and 4+, the $1.59 of Opus per ticket that reaches a third attempt, the three Projects-page tickets' causes (browser tests, no edit, an f-string panel), and ADR 58's answer
- `.softfield/cards/f294-plan-tail.tmp`, a stray file the planner left by mistake, is removed (`rm`)
- `tests/runner/test_config.py`, which reads the file, still passes (no new test: the change is to instructions only)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
