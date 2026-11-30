---
id: f312-02-short-merge-messages
milestone: f312-looking-at-how-commits-are-made
difficulty: 3
depends_on: [f312-01-plain-subjects]
files:
  - runner/messages.py
  - runner/developer_job.py
  - runner/lead_job.py
  - docs/workflow.md
tests:
  - tests/runner/test_messages.py
  - tests/runner/test_loop.py
agent: lead
area: factory
---

## Goal
A ticket's merge reads like a good commit: a short subject from the card key and the ticket's name, and a wrapped body with the goal and one line on how it went, without the list of changed files.

## Context
Read D2 in `.softfield/cards/f312-looking-at-how-commits-are-made.md`.
- `runner/messages.py`: `merge_message` and `finish_message`, and `_subject`. The subject is `F305: temp files in memory` for `f305-02-temp-files-in-memory` (card key upper-case, the slug after the number as words); at most 72 characters, cut at a word, never "…". The body is wrapped at 72: the goal, a blank line, one line on how it went (attempts, earlier gate failures, model and gate minutes, tokens), a blank line, `Spec: .softfield/tasks/done/<file>`. `_changes`, the `Changed:` block and `Defined by:` go.
- `runner/lead_job.py`: a lead ticket's merge subject is `f"{task.id}: {task.goal}"`; it uses the same subject and wrapped goal.
- `runner/developer_job.py` `_merge` passes `changes` only for the list that goes; drop what is then unused (`numstat` stays if anything else reads it).
- The `Task:`, `Agent:`, `Model:`, `Attempts:` trailers don't change: the review and `softfield commits` (`local_model_commits` in `runner/gitops.py`) read them, not the subject.
- `docs/workflow.md`, "Who made each commit": the merge's shape in one line.

## Done when
- `f305-02-temp-files-in-memory`'s merge subject is `F305: temp files in memory`; a slug that would pass 72 is cut at a word, with no "…"
- no body line is over 72 characters, and the goal is in the body whole
- the body has no `Changed:` and no `Defined by:`; it has the how-it-went line and `Spec:`
- `local_model_commits` still finds a new merge with its task and attempts
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 2
```
