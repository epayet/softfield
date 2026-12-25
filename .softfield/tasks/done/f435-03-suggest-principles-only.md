---
id: f435-03-suggest-principles-only
milestone: f435-when-i-drop-a-memory-update
difficulty: 3
depends_on: []
agent: lead
files:
  - runner/prompts.py
  - runner/instructions/lead.md
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
Every job that suggests memory lines suggests principles, not what one incident taught, and suggests nothing when it has no principle.

### Context
Read `.softfield/cards/f435-when-i-drop-a-memory-update.md`, D7 and D8: the bar is there, with a dropped line and the principle behind it to use as the example. The owner (2026-12-25): the lines they drop are "usually too narrow or specific to one thing that happened. Especially for the engineering one, these should be principles to follow".
- `PLAIN_MEMORY` in `runner/prompts.py` is already in all three briefs (`REVIEW`, `_PLANNER_TAIL`, `REPORT`): the bar goes there once. It passes through `.format`, so it holds no braces.
- `REVIEW`'s item 8 and `REPORT`'s Memory section each gain only what is theirs in D8. "At most two" in the review stays.
- `runner/instructions/lead.md`, Review item 8 ("How the work went"), says the same bar in one sentence.
- Tests to follow: `test_every_brief_that_suggests_memory_asks_for_plain_words_once` and `test_the_leads_review_section_says_what_engineering_means_in_the_briefs_words` in `tests/runner/test_prompts.py`.

### Done when
- the five briefs (review, the factory's review, report, card, general) each say the bar once, with its example, and that suggesting nothing is the normal result
- the review asks for the two cards an `engineering` line would have helped, named in the lesson before the quoted line, and for no line when there is only one
- the weekly report asks for at most one `engineering` principle from lessons that two or more of the reviews share
- a rule the owner states themself ("always", "never", "from now on") needs no second card
- `lead.md`'s review item 8 says the same bar
- nothing visible on the dashboard
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
