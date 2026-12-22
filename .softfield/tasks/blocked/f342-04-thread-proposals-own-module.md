---
id: f342-04-thread-proposals-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
max_diff: 2500                      # a move counts its lines twice: removed and added
depends_on: [f342-03-card-page-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread_proposals.py
---

### Goal
The proposals on a thread (the strip of steps, each proposal's standing, the build plates) live in their own module, `factory_dashboard/thread_proposals.py`, with their tests in `tests/factory_dashboard/test_thread_proposals.py`; nothing they do changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5), and f342-02's commit, which moved the thread's review out the same way.
- Move from `factory_dashboard/thread.py`: `class Proposal`, `def _has_proposals`, `def _proposals`, `_STEP`, `_KIND_COLOR`, `class BuildPlate`, `def _build_plate` and the constants only they use. `def thread_page` stays and imports them (D3).
- Move to `tests/factory_dashboard/test_thread_proposals.py` from `tests/factory_dashboard/test_thread.py`: `test_the_strip_shows_each_proposal_open_or_answered`, the section `# --- one strip of steps (F210 D3, D8)`, `# --- a proposal says where it stands (F31 D3, f31-02)` and `# --- F321: thread card head plates for build plants`, with their helpers.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_thread_proposals.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_thread.py` passes
- `tests/factory_dashboard/test_thread.py` is at most 1,700 lines
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```
