---
id: f439-03-agents-filter-built-once
milestone: f439-clean-ups-from-reviews-9
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/agents.py
  - tests/factory_dashboard/test_agents.py
tests:
  - tests/factory_dashboard/test_agents.py
---

### Goal
The Agents page's project and milestone filter is built by one helper, which its four queries' functions use.

### Context
D3 in `.softfield/cards/f439-clean-ups-from-reviews-9.md`. All the code is in `factory_dashboard/agents.py`:
- `def efficiency`, `def agents_roles`, `def by_kind_data` and `def rating_data` each start with the same lines building `base_cond` and `base_params`. Move them to one private helper, `_only(project, milestone)`, returning the condition's text and its list of parameters.
- Each function adds its own conditions and parameters after the helper's, as today (`efficiency` adds the agent, `by_kind_data` the coding games).
- The project and the milestone stay `?` parameters, never written into the SQL text.
- `lead_split_data` filters in another module: leave it.

`test_milestone_filter_filters_every_query` and `test_by_kind_milestone_filter_limits_bay` in `tests/factory_dashboard/test_agents.py` cover the efficiency table and the by-kind bay. Add a test for the two others.

### Done when
- `"p.name = ?"` and `"m.key = ?"` are each written once in `factory_dashboard/agents.py`
- `/agents` and `/agents?milestone=f1` show the same rows, counts and ratings as before
- a new test pins that, with a milestone given, `agents_roles` counts only that milestone's jobs and `rating_data` holds only its tickets' ratings, and that without one both hold the whole project's
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 634
gate_failures: []
tokens: 293234
```
