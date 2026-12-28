---
id: f459-01-options-on-a-question
milestone: f459-let-me-tap-an-option-on
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/planner.py
  - runner/prompts.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_prompts.py
---

### Goal
The lead gives a question on a thread its options and its pick, and the runner reads and keeps them.

### Context
Read D1, D2, D5 and D6 in `.softfield/cards/f459-let-me-tap-an-option-on.md`.
- In `runner/planner.py`: `_kind` checks a `choice` key point's `options` and `pick`; that check becomes one function both use. `_outcomes` reads a thread's points. `parse_reply` puts `_remembered`'s reason in `note`, and `runner/planner_job.py` stores no points when `note` is set; `ignored` is the field for a reason that costs nothing else, and a title's reason may be there too, so both must show.
- `history` and `_exported` in `runner/planner.py` write a point's words.
- In `runner/prompts.py`: the bullet on key points' `kind` in `_PLANNER_TAIL`, and the block's example under it. If F458's ticket has moved that bullet into a constant by then, the new rule on questions stays outside the constant: the setup's guide has its own rule for questions.
- `PLANNER_BUILD` and `PLANNER_APPROVED` ask for no `question` point: leave them.

### Done when
- a `question` point with 2 to 4 options and a pick is read with them; one without options, or with null for both, reads as before
- bad options or a bad pick on a `question` point, and any options on a point of another outcome, are left out: the other points and the proposals are still read, `note` is None, `ignored` says which point and why, and a `question` point's answer ends with "(Its options couldn't be read.)"
- a bad `choice` key point still makes the block unread, with the same words
- a `remember` point without a suggestion line becomes `info`, with its reason in `ignored` and `note` None, so the reply's points are kept
- a reply with both a bad title and bad options gives both reasons
- a thread's history and its export list a question's options, each label with its text, and say which is the lead's pick
- both planner prompts say: a question between options carries `options` and `pick`, and doesn't repeat them in its answer or action; a question with no list of answers has neither; one a plan in the same reply carries as a `choice` is only named by the point, without options. The example shows a `question` point with both fields, and `parse_reply` accepts a reply built from it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
