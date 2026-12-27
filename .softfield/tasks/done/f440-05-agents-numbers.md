---
id: f440-05-agents-numbers
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 5
depends_on: [f440-02-page-plate-on-runs]
files:
  - factory_dashboard/agents.py
  - factory_dashboard/templates/agents.html
tests:
  - tests/factory_dashboard/test_agents.py
---

### Goal
The Agents page's table shows right numbers under plain headings, with the agents no longer used folded away.

### Context
The picture to build is the "Every number" panel in Proposed under "/agents" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1 and D5 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `def _efficiency` in `factory_dashboard/agents.py` divides a developer's attempts, minutes and tokens by every merge, lead tickets included, so Opus reads "0.0" and Sonnet "0.2" attempts a merge. Divide by the tickets in `attempt_ticket_ids` that the agent merged, and count only its developer jobs' tokens.
- `tokens_per_second` goes, from the class and the page.
- "No longer used": no job in the 30 days before now. The route takes `Now`, as `factory_dashboard/runs.py` does.
- `test_efficiency_numbers_for_fixture_local_agent` and `test_agent_on_two_models_gets_a_row_per_model` in `tests/factory_dashboard/test_agents.py` read the cells by place.

### Done when
- the headings are Agent, Jobs, Merged, First time, Tries a merge, Minutes a merge, Tokens a merge, Went to the lead, Fails most on, Spent
- "None" is nowhere on the page; an agent with no developer ticket merged has a dash in the three per-merge cells, whatever it merged as the lead
- an agent that merged 1 developer ticket in 3 tries and 5 lead tickets shows 3.0 tries a merge
- tokens print short (5.6M)
- the rows by model are in a closed fold "By model", and the agents with no job in 30 days in another that says how many; with none, there is no such fold
- Who did what leaves out those agents, and the roles nobody left in it has done
- the page plate opens the page with the number of agents at work this month
- "Ratings start after f1-24.", the terminal command, `[roles]` and "ADR 32" are gone from the page; an empty Eligibility or Ratings panel isn't drawn
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 3604
gate_failures: ['task-tests', 'stopped']
tokens: 5065441
```
