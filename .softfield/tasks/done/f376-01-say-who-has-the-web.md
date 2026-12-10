---
id: f376-01-say-who-has-the-web
milestone: f376-factory-suggestion-tell-the-planner-that
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/planner.py
  - runner/prompts.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_prompts.py
---

### Goal
The planner knows the tickets it writes run without the web, and a lead ticket knows it has none and stops rather than guesses.

### Context
Read `.softfield/cards/f376-factory-suggestion-tell-the-planner-that.md` (D1–D3) and `.softfield/adr/33-the-planner-can-search-the-web.md` (items 3 and 4).
- `_WEB` in `runner/planner.py` (near "ADR 33 items 4 and 5") gains one sentence after the one it has, in the same plain voice: nothing else the factory runs has the web (developers, lead tickets, checkpoints, reviews), so a fact a ticket needs from a page (a version, an API's shape, a price) goes into its Context while planning, with its link.
- `LEAD_TICKET` in `runner/prompts.py` gains one sentence beside "If the ticket can't be done as written": you have no web; if the ticket needs a fact from a page that it doesn't give, change nothing and say which fact in your final message, never guess it.
- **No tool list changes:** `runner/claude.py` and `runner/agents.py` stay as they are.
- Follow `test_the_prompt_says_once_that_a_page_is_information_and_its_links_are_named` in `tests/runner/test_planner.py` for the planner's test, on a card's thread and the general one.

### Done when
- the planner's prompt, on a card's thread and on the general thread, holds the new sentence once, and still holds the web line once
- `prompts.LEAD_TICKET` says the job has no web and to name the missing fact rather than guess
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
