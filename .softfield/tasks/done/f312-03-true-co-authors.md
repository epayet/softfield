---
id: f312-03-true-co-authors
milestone: f312-looking-at-how-commits-are-made
difficulty: 5
depends_on: [f312-02-short-merge-messages]
files:
  - runner/gitops.py
  - runner/session.py
  - runner/developer_job.py
  - runner/lead_job.py
  - runner/review_job.py
  - runner/planner_job.py
  - runner/requests.py
  - runner/owner.py
  - runner/bench.py
  - runner/config.py
  - docs/workflow.md
tests:
  - tests/runner/test_gitops.py
  - tests/runner/test_loop.py
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
  - tests/runner/test_order.py
agent: lead
area: factory
---

## Goal
Every commit is authored by the owner, and the agent that did the work is a `Co-Authored-By:` trailer GitHub can show: Claude and Copilot with their profiles, a local or cloud model by its name.

## Context
Read D3 and "What we know" in `.softfield/cards/f312-looking-at-how-commits-are-made.md`, and the table in `docs/workflow.md`, "Who made each commit".
- `runner/gitops.py`: a function giving an agent's co-author line from its `[agents]` entry: harness `claude` → `Claude <Model> <noreply@anthropic.com>` (model `opus` → `Claude Opus`); `copilot` → `Copilot <198982749+Copilot@users.noreply.github.com>`; anything else → `<model> (local) <agent-id@softfield.invalid>`, `(cloud)` for a non-local one. An agent's `co_author = "Name <email>"` overrides it; read it where agents are loaded (`runner/config.py`).
- Each commit made for an agent's job adds its line beside the existing trailers: developer merges and WIP, lead tickets, escalations, directions, finishes, checkpoints (Claude's and the stand-in's), reviews, planner drafts and namings. Pass the agent that actually ran the job, not a constant.
- The runner's bookkeeping and the owner's requests (planted, approved, signed off, the board's order, session reports, verdicts, merging main into a branch) get no co-author.
- No commit passes `--author LOCAL_MODEL_AUTHOR` or `RUNNER_AUTHOR` any more: remove the constants and their uses. Where git may have no identity configured (`runner/setup.py`'s first commits, the `-c user.name` uses in `runner/planner_job.py` and `runner/session.py`), keep that fallback under its own name.
- `local_model_commits` keeps reading the `Agent:` trailer; its `author` field now reads the co-author line when there is one.
- Tests asserting `Softfield runner` or `Softfield local model` as author change with it.
- `docs/workflow.md`: the table's Author column is the owner throughout, with a Co-author column.

## Done when
- a local-model merge is authored by the repo's git user and ends with `Co-Authored-By: qwen/qwen3.6-35b-a3b (local) <local-qwen3.6-35b-a3b@softfield.invalid>` beside `Agent: local-model` and `Task:`
- a lead ticket run on `claude-opus` carries `Co-Authored-By: Claude Opus <noreply@anthropic.com>`; a stand-in checkpoint on `copilot-auto` carries Copilot's line
- an agent with `co_author` set uses it as written
- a plant, an approval and a session report have no co-author and are authored by the git user
- `parse_trailers` reads the co-author with the other trailers, and `softfield commits` lists the same commits as before
- nothing in `runner/` passes `--author`
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
