---
id: f335-01-readme-start-and-difference
milestone: f335-improve-what-the-what-makes-softfield
agent: lead
difficulty: 3
depends_on: []
files:
  - README.md
  - docs/what-softfield-is.md
tests:
  - tests/runner/test_cli.py
---

### Goal
Open `README.md` with the commands a newcomer needs and the owner's own points on what makes Softfield different, and bring `docs/what-softfield-is.md` in line.

### Context
- The words: "Draft of the README's top" in `.softfield/cards/f335-improve-what-the-what-makes-softfield.md`, with its Decisions D1 to D4 and D7. The owner approved the draft: keep its words, and fix only a fact the code contradicts.
- Check the commands against `runner/cli.py` and the claims against `runner/setup.py`, `runner/push.py` and `runner/memory.py`.
- `docs/what-softfield-is.md`: "What sets it apart" has six points. It lacks mock-ups, the taste files that grow with the owner, the choice of agents, and new projects that stay on the computer.
- Leave the "Install" table and its count of questions as they are: tickets of another card change them.
- No test reads the README, on purpose (D7): add none.

### Done when
- `README.md` starts with the draft's opening sentence, "Start", then "What makes it different", then "Status" and the rest in today's order; the old four bullets and the "In one line" paragraph are gone from it
- the draft's "What it looks like" is left out, except its "Built with it" lines, which end "What makes it different" for now
- the commands to install, `softfield setup` and `softfield init` are in one code block only, under "Start"; "Install" still explains `softfield setup`, `uv tool update-shell` and the table, and "Your first project" still explains `doctor` and `create`
- the warnings under "Before you install, know this" stay whole where they are, and "Start" says them in one line
- every link inside `README.md` leads to a heading or file that exists, and "Working on Softfield" still names the right first steps
- "What sets it apart" in `docs/what-softfield-is.md` also covers the four things it lacks, folded into its points where one fits; its "Compared with" section is unchanged and the page stays at about 60 lines
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
