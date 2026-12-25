---
id: f435-01-suggestions-read-your-drops
milestone: f435-when-i-drop-a-memory-update
difficulty: 4
depends_on: []
agent: lead
files:
  - runner/memory.py
  - runner/prompts.py
  - runner/planner.py
  - runner/planner_job.py
  - runner/milestone.py
  - tests/runner/test_memory.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
  - tests/runner/test_milestone.py
tests:
  - tests/runner/test_memory.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
  - tests/runner/test_milestone.py
---

### Goal
Every job that suggests memory lines (a milestone review, a planner reply, the weekly report) first reads the owner's latest dropped suggestions, with the reason when they gave one.

### Context
Read `.softfield/cards/f435-when-i-drop-a-memory-update.md`, D1 to D4: the names, the limits and the text are there. Write the tests first.
- The reader sits beside `state` in `runner/memory.py`. A drop is a `remember` request whose JSON value has `"keep": false`; its `"why"` may be missing (all 27 drops so far). A real value: `{"keep": false, "verb": "remember", "scope": "engineering", "text": "A rule that counts days is tested with days when nothing ran, …", "old": ""}`, subject `f407/r1`, result `dropped`. `source_words` names where it came from. A Forget has no `text`: its line is `old`.
- The three prompts: the review's is built in `runner/milestone.py` (`prompt = template.format(…)`, the round's text is appended after it); the planner's by `prompt` in `runner/planner.py`, called in `run_planner` in `runner/planner_job.py`; the report's by `report_prompt` in `runner/prompts.py`, called in `run_report` in `runner/planner_job.py`.
- Read the drops through `_record`, as those jobs read the rest: a failed read never stops a job.
- The review and the planner pass their project's name; the report passes none, with a limit of 40.
- If f357-04 is already merged, the report already asks for a Remember line from repeated reasons: extend that one sentence to cover both lists, don't write a second.
- `_remember` in `runner/requests.py` doesn't change.

### Done when
- `drops` gives the 15 to show as D2 says: with 20 drops, 3 of them old and with a reason, those 3 are in it; another project's lines are left out when a project is named, and in when none is
- a suggestion refused when kept and then dropped is listed once; one that was kept, or whose value isn't readable JSON, isn't listed
- `drop_reason` gives the reason, `""` for a drop without one, and None for a waiting or kept suggestion
- each of the three prompts holds the lines and how to use them, "no reason given" where there is none, and is unchanged when nothing was dropped
- a reason holding `{braces}`, line breaks or 2,000 characters breaks no prompt and takes one line
- the weekly report's prompt asks for at most one suggestion from reasons, only when two or more say the same thing
- nothing visible on the dashboard yet
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
