---
id: f482-02-planner-prompts-filled-one-way
milestone: f482-clean-ups-from-reviews-20
agent: developer
difficulty: 2
depends_on: []
tests_only: true
files:
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
The tests of the two planner prompts name the pair once and fill a prompt in through one helper.

### Context
D3 in `.softfield/cards/f482-clean-ups-from-reviews-20.md`. One long file: search it for `PLANNER_GENERAL` and `.format(`; don't read it whole.
- **Three names near the top, above the first test:**
  - `PLANNERS = (prompts.PLANNER, prompts.PLANNER_GENERAL)`
  - `both_planners = pytest.mark.parametrize("text", PLANNERS, ids=["card", "general"])`
  - `_filled(text: str) -> str`, which returns `text.format(thread="F1", card="f1", comments="", text="x", threads="none")`
- **A test parametrized with the pair alone** takes `@both_planners`. In `test_the_planner_answers_a_question_about_a_suggestion` the argument is called `template`: it becomes `text`.
- **A loop over the pair** goes over `PLANNERS`, and `LEAD_PROMPTS` takes it too. A list that holds the pair beside other prompts takes `*PLANNERS`, with its `ids` as they are.
- **Every planner prompt filled in with `format`** goes through `_filled`, the two that pass "F7" and "Hi" too: nothing they check depends on those values.
- Tests that use only one of the two prompts keep naming it. The `format` calls of the review and report prompts stay.

### Done when
- `prompts.PLANNER` and `prompts.PLANNER_GENERAL` stand side by side in `PLANNERS` only
- `threads="none"` is in the file once, in `_filled`
- no test is removed, and every assertion stays word for word
- the listed `tests:` pass, before and after the change, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)
