---
id: f457-01-keep-the-jobs-last-words
milestone: f457-when-a-lead-ticket-is-blocked
agent: lead
area: factory
difficulty: 4
depends_on: []
files:
  - runner/lead_job.py
  - runner/ticket_checks.py
  - runner/planner.py
  - runner/owner.py
  - runner/prompts.py
tests:
  - tests/runner/test_lead_job.py
  - tests/runner/test_ticket_checks.py
  - tests/runner/test_planner.py
  - tests/runner/test_owner.py
  - tests/runner/test_prompts.py
---

### Goal
A lead ticket blocked because it changed nothing keeps the job's last words: a few lines in its footer, its owner item and the runner's message on the card's thread, and the whole message in the run's folder.

### Context
Read D1 to D4 in `.softfield/cards/f457-when-a-lead-ticket-is-blocked.md`.
- `def _settle_or_step_up` and `def _settle_lead_task` in `runner/lead_job.py`: today only the job's session id reaches them; the words are the `text` of its `JobResult`. A ticket whose work waited for main has no job, so no words.
- `def block`, `def blocked_text` and `def _look_at_block` in `runner/ticket_checks.py`, `def look_text` in `runner/planner.py`, `def owner_items` in `runner/owner.py`.
- `def footer_fields` in `runner/card_docs.py` reads one line per field, so the words must be one line.
- `factory_dashboard/planning.py` finds the look by its start, `<ticket> blocked:`; keep it.
- New tests go in the files above, not in `tests/runner/test_loop.py`, which is over its size limit; `tests/runner/test_lead_job.py` already imports its helpers.

### Done when
- a lead ticket whose job changes nothing and ends with a message is blocked with the footer's `reason: the lead ticket changed nothing` as today and a `said:` line with the cut words
- its owner item's text is today's line, "· N tickets wait behind it" included, then a newline and the words
- the runner's message on the card's thread has a line `It said: “…”` after the reason, says "It left no branch", and names the folder where `final-message.md` holds the whole message, uncut
- the cut leaves out code blocks and tables, removes bold, code, heading and list marks, keeps a link's words without its address, is one line of at most 400 characters, and ends with "…" on a whole word when cut
- a milestone's verdict writes the same owner item text, words included
- a job with an empty message, and a block for any other reason, give the same footer, item and thread message as today
- the commit's subject, the console line and the session report don't carry the words
- the lead ticket's prompt says to open the final message with the reason, in two or three plain sentences the owner will read, when it changes nothing
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
