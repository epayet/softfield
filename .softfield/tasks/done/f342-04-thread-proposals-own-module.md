---
id: f342-04-thread-proposals-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
max_diff: 2500                      # a move counts its lines twice: removed and added
depends_on: [f342-07-thread-messages-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/thread.py
  - factory_dashboard/proposal.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread_proposals.py
---

### Goal
The proposals on a thread (the strip of steps, each proposal's standing, the build plates) live in their own module, `factory_dashboard/thread_proposals.py`, with their tests in `tests/factory_dashboard/test_thread_proposals.py`; nothing they do changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5, D7), and f342-07's commit (`git log -3 --stat`), which moved the thread's messages out the same way.
- Move from `factory_dashboard/thread.py`:
  - the list: `REVISING`, `_KIND_COLOR`, `_STEP`, `class Proposal`, `def _has_proposals`, `def _proposals`, `def _state`, `def _listing`, `def _since`
  - where one stands: `REPLACED`, `SENT_BACK_WORDS`, `class Note`, `class Sent`, `class Standing`, `def _worked`, `def _lead_since`, `def _sent`, `def _standing`
  - the card head's plate: `class BuildPlate`, `def _build_plate` (it takes `Message` from f342-07's module, `factory_dashboard.thread_messages`)
- `def _replaced` and `def _reply_proposals` stay in `thread.py` for now: f342-08 moves them with the since-the-review plate.
- `factory_dashboard/proposal.py` imports `_KIND_COLOR`, `_has_proposals`, `_proposals` and `_standing` from `thread.py`: point it at the new module.
- Move from `tests/factory_dashboard/test_thread.py`, with the helpers and constants only they use:
  - `test_the_strip_shows_each_proposal_open_or_answered`
  - the section `# --- one strip of steps (F210 D3, D8)`, whole
  - the section `# --- a proposal says where it stands (F31 D3, f31-02)`, whole
  - the section `# --- F321: thread card head plates for build plants`, up to and including `test_a_built_thread_shows_the_card_built_tag_when_card_meta_is_absent` and no further: what follows under that header (the since-the-review plate, the stars) isn't about build plates
- A helper that a test left in `test_thread.py` also uses (`_card_section` is) stays there, and the new test file imports it; `test_thread.py` imports nothing from the new one.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.
- If a listed name turns out to be needed on both sides, put it where the imports still run one way (D3), and say so in your final message: that is no reason to stop.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_thread_proposals.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_thread.py` passes
- `factory_dashboard/thread_proposals.py` doesn't import `factory_dashboard/thread.py`, and neither does `factory_dashboard/proposal.py`
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
