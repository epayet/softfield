---
id: f450-04-pages-say-approved-with-your-note
milestone: f450-the-send-back-with-a-note
difficulty: 5
depends_on: [f450-02-approve-with-a-note-in-the-runner]
files:
  - factory_dashboard/thread_proposals.py
  - factory_dashboard/queue.py
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/templates/thread.html
tests:
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_queue.py
---

### Goal
A plan approved with a note says so on its page, its thread and the Queue page, never "sent back".

### Context
- Decision D6 in `.softfield/cards/f450-the-send-back-with-a-note.md`; the picture is `.softfield/cards/f450-mockup/approve-with-note.html` (Proposed, "After pressing").
- The request is a `send_back` whose value has `"approve": true`: read it with `planner.approves` in `runner/planner.py`, never by hand. No button sends it yet, so the tests write the request.
- `factory_dashboard/thread_proposals.py`: `_sent` and `Sent` say what was sent (`_sent` skips the send-back's own message by its first words, `SENT_BACK_WORDS`; `planner.APPROVED_WITH_WORDS` must be skipped too). `_build_plate` reads the desk item's hold and the runner's last line.
- What `runner/approvals.py` and `runner/planner.py` write: the runner line `approvals.NOTED`, and a held item starting with `planner.NOTE_ITEM`.
- `factory_dashboard/templates/proposal.html` draws "Sent back …" in `#sent`; `factory_dashboard/templates/thread.html` draws `#steps-note`.
- `factory_dashboard/queue.py`: `pending` picks a different `Way` by a request's value, as it does for `BUILT`.

### Done when
- The proposal's page, while the request waits and once the lead has it, says "Approved with a note", "Approved with 2 comments" or "Approved with 2 comments and a note" and the time, and "The lead works it in, then the tickets are queued." The comments and the note show as for a send-back, each once.
- The thread's `#steps-note` says "You approved this with changes: the lead is working them in, then its tickets are queued." until the lead replies.
- Once approved, it says "Approved with your note", when, and how many tickets are queued. Held, it says "Approved with your note · held for you" and the reason. Neither says "Planted to build".
- The Queue page's row says "Approved with a note · F6, <title>" and "the lead works it in, then its tickets join the line".
- A plain send-back and a plan planted to build show as today on all three pages.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 7443
gate_failures: ['lint', 'mypy']
tokens: 17701689
```
