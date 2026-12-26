---
id: f303-05-plant-a-cards-seed
milestone: f303-from-a-factory-suggestion-add-a
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/proposal.html
  - runner/requests.py
  - runner/planner.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_requests.py
  - tests/factory_dashboard/test_proposal.py
agent: lead
area: factory
---

## Goal
Let a `seed` the lead proposes on a card's thread be planted with its Plant it button, as a general-thread seed is, and let the plant settle it on that thread.

## Context
- The bug (2026-11-26, F303's thread): the owner pressed Plant it on three seeds of F303's thread. The page posted `plant` with subject `general/seed-requests-split` (and two more); the runner refused each with "the general thread has no proposal seed-…", the refusal shows nowhere (a wordless request), and the seeds came back open.
- `factory_dashboard/templates/proposal.html`: the seed's button posts the subject `"general/" ~ proposal.id` on any thread; post `<thread>/<proposal id>` instead, as the other buttons name their thread.
- `runner/requests.py`: `_seed` refuses any thread but the general one ("only the general thread's seeds are planted, not …'s"); look the proposal up on the subject's thread with `metrics.find_proposal`. Its note says where it came from ("from the general thread's seed-1"; "from F303's seed-1" for a card's, with `planner.thread_name`). `_settles` returns the general thread for a worked `plant`; return the subject's thread for any `<thread>/<id>` subject, so `_close_if_settled` can close a card's thread once its last proposal is planted.
- `runner/planner.py`: `_about` gives a seed the request `("plant", "general/<id>")`; give it `("plant", "<card>/<id>")`.
- `tests/runner/test_planner.py` has the refusal "only the general thread's seeds are planted, not F7's" as a case of a parametrized test; this ticket changes that behaviour: replace the case with a test that `f7/seed-1` plants. `test_approving_a_general_threads_seed_plants_it_the_same_way` and `test_planting_every_seed_of_the_reply_closes_the_general_thread` are the examples; `tests/factory_dashboard/test_proposal.py`'s `test_a_seeds_button_posts_plant_about_its_general_id` is the button's.
- `.softfield/tasks/ready/f299-01-plant-says-who-suggested.md` comes after this one and edits `_seed`'s note: keep the note one plain sentence it can drop.

## Done when
- on a card's thread, a seed's Plant it posts `plant` with subject `<card>/<id>`; on the general thread it still posts `general/<id>`
- a `plant` of `f7/seed-1`, a seed in F7's thread's latest list, plants an idea card from its words, and the proposal shows as approved on F7's thread
- planting the last open proposal of a card thread's latest list closes the thread as approving a plan does
- a `plant` naming a thread that has no such proposal, or a proposal that is not a seed, is still refused with its reason
- the general thread's seeds plant and settle as before
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
