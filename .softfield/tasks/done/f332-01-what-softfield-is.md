---
id: f332-01-what-softfield-is
milestone: f332-write-a-one-page-what-softfield
agent: lead
difficulty: 3
depends_on: [f255-01-a-welcoming-readme]
files:
  - docs/what-softfield-is.md
  - README.md
  - docs/how-it-works.md
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_cli.py
---

### Goal
Write `docs/what-softfield-is.md`, a one-page "What Softfield is", and open `README.md` with a short version of it, so a newcomer understands in a minute what Softfield is and how it differs from other agent tools.

### Context
- The text to start from, the checked research and D1 to D5: "Draft of the page", "The research, checked again" and "Decisions" in `.softfield/cards/f332-write-a-one-page-what-softfield.md`. The draft is as the owner approved it: keep its words, fix only a fact the code contradicts.
- Check each claim about Softfield against the code: the gates in `runner/gates.py` and `docs/how-it-works.md`, the roles in `tests/fixtures/softfield-machine.toml`, attempt 3 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md`, the learnings log in `.softfield/adr/02-software-factory.md`.
- `README.md` was rewritten by `f255-01-a-welcoming-readme` (D1 and D2 of `.softfield/cards/f255-make-a-readme-up-to-date.md`). Replace only its opening "what Softfield is" paragraph; keep its honest status line and everything below.
- No prices, model versions or competitor names in `README.md` (D1, D2).

### Done when
- `docs/what-softfield-is.md` holds the draft page, stays at about 60 lines, and its "Compared with" section is dated and links each product's own page
- `README.md` opens with: what Softfield is in two lines, the one line, the four strongest of the six points in a line each, and a link to `docs/what-softfield-is.md`; no competitor named
- step 6 of `docs/how-it-works.md` describes attempt 3 as ADR 58 does (Sonnet does the work on the same branch; no lead direction), D5
- a test in `tests/runner/test_cli.py` reads `docs/what-softfield-is.md`, finds every relative Markdown link, and checks each points at an existing file; a made-up link fails it. It also checks `README.md` links `docs/what-softfield-is.md` (D4)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
