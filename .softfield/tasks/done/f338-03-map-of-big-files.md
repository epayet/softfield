---
id: f338-03-map-of-big-files
milestone: f338-a-quarter-of-developer-attempts-still
depends_on: []
agent: lead
difficulty: 4
area: factory
files:
  - runner/prompts.py
  - runner/instructions/developer.md
tests:
  - tests/runner/test_prompts.py
---

### Goal
A developer's prompt lists the long files its ticket names, with their length and the line of each name the ticket's Context gives, and tells it to read them in parts.

### Context
- Read "What we know" and D3 in `.softfield/cards/f338-a-quarter-of-developer-attempts-still.md`. f327-01 named `review_ideas` and `idea_vals` in its Context, then read `factory_dashboard/milestones.py` (1,212 lines) and three test files whole in its first step, and lost them from its window by step 3.
- In `runner/prompts.py`: `LOCAL` and `local_prompt` (its `extra` goes after the finish line and carries the retry's words; the map goes before the finish line, so the finish line stays last). The ticket's parsed `files`, `tests` and Context come from `runner/tasks.py`'s `Task`.
- The map: for each path in `files:` and `tests:` that exists in the repo and is over 400 lines, one line: the path, its length, and the line of each backticked name in Context found in it as `def name`, `class name` or `async def name`. Under the lines, once: "These files are long: Grep for what you need and Read it with offset and limit, 200 lines at a time; reading them whole fills your room and what you read first is lost." No map when no file is over 400 lines.
- `runner/instructions/developer.md` has 10 of its 15 notes: add one saying the same for any file over 400 lines, the ticket's or not, citing f327-01.

### Done when
- a ticket naming a 1,200-line file whose Context backticks a function defined in it at line 412 gets a prompt with that file, "1,200 lines" (or the exact count) and line 412, before the finish line
- a name not found in the file, a file that doesn't exist yet, and a file under 400 lines add nothing; a ticket with no long file gets today's prompt, word for word
- the finish line is still the prompt's last instruction before `extra`
- `runner/instructions/developer.md` has the new note, and still at most 15
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
