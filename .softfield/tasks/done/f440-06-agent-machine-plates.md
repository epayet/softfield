---
id: f440-06-agent-machine-plates
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
agent: lead
depends_on: [f440-05-agents-numbers]
files:
  - factory_dashboard/agents.py
  - factory_dashboard/templates/agents.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_agents.py
---

### Goal
The Agents page opens with a machine plate for each agent at work: what it does and its few numbers that matter.

### Context
The picture to build is the row of plates in Proposed under "/agents" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D8 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- The numbers come from what f440-05 left in `factory_dashboard/agents.py`: the efficiency rows, and the role counts of `def agents_roles`. Compute nothing twice.
- What an agent does is said from the roles it has jobs in, most first, in plain words, not from a list of agent names.
- The colour is the agent's token, as in `factory_dashboard/templates/agents.html`'s other panels; the notch and readouts are in `factory_dashboard/static/dashboard.css`.
- f440-05 wrote the page plate's markup by hand in `factory_dashboard/templates/agents.html`: D1 wants the one macro, `page_plate` in `factory_dashboard/templates/_partials/page_plate.html`, as `factory_dashboard/templates/runs.html` calls it.
- Its two folds, "By model" and the agents with no job in 30 days, are `<details class="fold …">`, and no rule in `factory_dashboard/static/dashboard.css` styles `.fold` on this page: they show as the browser's bare text.

### Done when
- the page plate comes from the `page_plate` macro, and says the same as now
- the two folds' summaries have the factory look, from the tokens, and are at least 44 px high on a phone
- one plate per agent with a job in the last 30 days, the one that spent the most first, above every table
- a plate has the agent's name, at most three kinds of work, and up to four readouts: the first three it has of Merged, First time, Reviews, Replies to you, Checkpoints, Minutes a merge, then Spent, always, "$0" included
- an agent that only answers the runner's checks says so in words
- apart from Spent, nothing on a plate is a dash or a zero
- at 390 px wide the plates stack and the page doesn't scroll sideways; the longest agent name stays inside its plate
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
