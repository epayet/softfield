---
id: f377-01-simpler-lines-plant-on-their-project
milestone: f377-simpler-in-stampu-views-py-stampu
agent: developer
area: factory
difficulty: 2
depends_on: []
files:
  - factory_dashboard/milestones.py
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
A review's quoted `Simpler:` line plants on the review's own project, whichever bullet it sits under, so a fix to a project's code never lands on Softfield's board.

### Context
- `.softfield/cards/f377-simpler-in-stampu-views-py-stampu.md`: "What happened" and Decision D1.
- `factory_dashboard/milestones.py`, `review_ideas`: the loop over a section's lines sets `area` from the nearest bullet above, then `target_project` from `area`. Add D1's case there: a line whose text starts with `Simpler:` takes the review's own project; its area is `product`, unless the review's project is the factory's own (`_factory_project` gives the factory's), where it stays `factory`.
- Tests: follow `test_a_quoted_line_under_product_is_a_product_idea` and `test_factory_idea_uses_factory_project_when_it_has_the_code` in `tests/factory_dashboard/test_milestones.py` (the second shows how to make another project hold the factory's code).

### Done when
- on a project that isn't the factory's, a `> Simpler: …` line under `- **Factory:**` gives an idea whose `project` is the review's project and whose `area` is `product`
- on the factory's own project, a `> Simpler: …` line under `- **Factory:**` keeps area `factory` and the factory's project
- a quoted line under `- **Factory:**` that doesn't start with `Simpler:` still plants in the factory's project, as today
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 574
gate_failures: []
tokens: 480594
```
