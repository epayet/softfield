---
id: f458-01-setup-questions-as-choices
milestone: f458-when-a-new-project-is-being
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/prompts.py
  - runner/instructions/bootstrap.md
tests:
  - tests/runner/test_prompts.py
---

### Goal
A project set up from the Projects page lists ADR 00's key points by kind, its open questions as choices with the lead's pick.

### Context
Read D1 to D4 in `.softfield/cards/f458-when-a-new-project-is-being.md`.
- In `runner/prompts.py`: the bullet "Give each key point its `kind`…" in `_PLANNER_TAIL` becomes a constant used there and in `SETUP`; `PLAIN_MEMORY` is the example to follow. `SETUP` and `_PLANNER_TAIL` both go through `format`. In `SETUP` it stands above the `---` that starts the guide.
- In `runner/instructions/bootstrap.md`, "From the Projects page": items 6 and 7 and the example block. Item 3's `question` points (npm missing, another language) stay as they are.
- In `tests/runner/test_prompts.py`: `test_both_planner_prompts_ask_for_each_key_points_kind_in_plain_words` is the example for the new test; `test_the_setup_prompt_is_the_guide_under_the_forms_values` and `test_bootstrap_has_the_projects_page_section_and_the_stack_step` keep their assertions.
- The reply's check, the review page and the send-back already handle choices: **change no code there.**

### Done when
- the rule on kinds is written once in `runner/prompts.py`, and the rendered planner prompts (a card's and the general one) read word for word as before
- the rendered setup prompt holds that rule, on a first round and on a later one
- the guide's item 6 says each of ADR 00's key points has a `kind`, following the rule above the guide, and doesn't repeat the rule
- item 7 says an open question the setup went ahead on is a `choice` key point of ADR 00, with ADR 00 and the skeleton written with the pick, and isn't asked again as a point; a `question` point is only for what stops the setup
- the guide's example block shows a key point with each `kind` allowed and a `choice` with two `options` and a `pick`, as the planner's does; a test reads the choice out of the example and `parse_reply` in `runner/planner.py` accepts a reply built with it
- "Both" step 10, the terminal's review in the chat, is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
