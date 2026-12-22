---
id: f398-01-simpler-plants-gather
milestone: f398-let-one-card-gather-several-small
agent: lead
area: factory
difficulty: 4
depends_on: []
files:
  - runner/planner.py
  - runner/requests.py
  - runner/prompts.py
  - factory_dashboard/sheet.py
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
---

### Goal
A `plant` whose text starts with `Simpler:` joins the project's open "Clean-ups from reviews" card instead of planting a card of its own, and the third line sends that card to the lead to plan and build.

### Context
- `.softfield/cards/f398-let-one-card-gather-several-small.md`: "What happened" and Decisions D1–D5.
- `runner/requests.py`, `_plant`: the slug loop (`planner.card_named`, `planner.holds`), the commit, `metrics.upsert_milestone`, and the "Plant and build" block at its end that queues the first planner message with `planner.BUILD`. The gathering reuses that block for the third line; its message says the card holds three clean-ups to plan and build together.
- `runner/planner.py`: `seed_card`, `next_key`, `card_named`, `holds`. Add `is_simpler(text)` and `GATHER = 3` here (D2, D4), with whatever helper finds the open clean-up card (D1: still `idea`, fewer than `GATHER` gathered bullets, no planner thread in `metrics.thread_cards`).
- `factory_dashboard/sheet.py`, `review_ideas`: replace its own `text.startswith("Simpler:")` with `planner.is_simpler` (one rule, one place).
- `runner/prompts.py`, `PLANNER`: add D5's sentence.
- Tests: follow `test_a_plant_to_build_queues_its_first_message_with_build` and `test_the_same_words_again_are_planted_already_and_write_nothing` in `tests/runner/test_requests.py`.

### Done when
- a first `Simpler:` plant on a project plants "Clean-ups from reviews" with the line as a bullet under Notes, and queues no planner message, whatever its `ask` and `build` say
- a second one adds its bullet to the same card in a commit of its own and queues nothing; the result starts `planted ` with the card's path
- the third queues the card's first planner message with build; a fourth plants `clean-ups-from-reviews-2`
- a card that has a planner thread, or isn't an idea, gathers no more lines
- the same line twice is "planted already" and writes nothing
- a plant that doesn't start with `Simpler:` behaves as today
- `PLANNER` says how a clean-up card is planned (D5)
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
