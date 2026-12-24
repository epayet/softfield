---
id: f311-02-split-request
milestone: f311-i-can-t-really-comment-on
difficulty: 5
depends_on: []
files:
  - runner/requests.py
  - runner/planner.py
tests:
  - tests/runner/test_requests.py
agent: lead
area: factory
---

## Goal
The owner's `split` request brings a card merged away back as its own card, with its notes and its thread, at the runner's next pick and with no Claude job.

## Context
- Read `.softfield/cards/f311-i-can-t-really-comment-on.md`, D2 (the steps, in order) and D4.
- The merge it undoes: `_merge` and `_merged` in `runner/requests.py` (the kept card's `### From <DUP>: …` section via `planner.merged_card`, the `git rm`, the export via `_export`, the threads' lines, `metrics.set_unread_merges`). `planner.merged_keys` reads the merge headings; `_kept_card` uses it to send a merged-away thread's messages on, so once the heading is gone they stay on the card's own thread.
- The example to follow for a request that changes main without Claude: `_drop_seed` (its constant `DROP_SEED`, its place in `_COMMITS`, its branch in the request dispatch, its tests under "`drop_seed`" in `tests/runner/test_requests.py`).
- A merge commit's subject: `F307 merged into F180 by the lead` (`git log --oneline --grep=merged` shows real ones, e.g. `e38d99c0`).
- Planting puts a card on the board: see what `_plant` does after writing the doc; `metrics.remove_cards` is what the merge did.
- Queueing the lead on a thread with a message: `_carry_on` (a `plan_message` request finished through `_plan_message`).
- A plan branch has drafts when `plan/<kept>` exists and differs from main: see how the merge refusal for "drafts on its plan branch" checks it (`auto_merge`).

## Done when
- `SPLIT = "split"`, subject a card's short key, no value; the dashboard can import it as it imports `DROP_SEED`.
- After a merge of `f12` into `f10` in a test repo, a `split f12` request: `.softfield/cards/f12-*.md` is back byte for byte as before the merge; f10's doc has no `### From F12` section and is otherwise as before the merge; `.softfield/planning/f12-*.md` is gone; one commit on main, `F12 split back out of F10 by the owner`.
- The card is back on the board; f12's thread is unarchived and its last lead line is "Split back out of F10: this is its own card again"; f10's thread's last lead line is "F12 split back out: its notes are on its own card again"; f12 is no longer among f10's unread merges.
- A message on f12's thread after the split stays on f12's thread.
- With drafts on `plan/f10`, a planner job is queued on f10's thread with the message from D2 step 5; with none, no job is queued.
- Refused, nothing changed, with a result saying why: no merge commit for the card; the card's doc already on main. With f10's section edited away, f12 still comes back and the result says the section wasn't found.
- No Claude job runs for any of it.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
