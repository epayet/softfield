---
id: f357-03-reviews-read-your-answers
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 3
depends_on: [f357-01-turn-down-request]
agent: lead
files:
  - runner/review_job.py
  - runner/prompts.py
  - runner/milestone.py
  - tests/runner/test_review_job.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_review_job.py
  - tests/runner/test_prompts.py
---

### Goal
Every milestone review reads the owner's last answers to review ideas, planted or turned down with their reasons, before it writes its own ideas.

### Context
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Done when, D4, D5). Write the tests first.
- The review's brief is `REVIEW` in `runner/prompts.py` (`REVIEW_FACTORY` is derived from it); it is formatted in `runner/milestone.py` beside `checkpoints=_checkpoint_list(…)`.
- `idea_answers(conn, project) -> str` goes in `runner/review_job.py`, reading `owner_requests` only: `plant` requests whose value has a `from`, and `turn_down` requests (f357-01), for the reviewed project, newest first, at most 20.
- An open request counts as an answer; a refused one doesn't.
- One idea can have several requests: since f357-02 a turned-down plate can be planted after all. The latest answer to an idea decides, as `_update_idea_states` in `factory_dashboard/sheet.py` does for the plate, so an idea is never listed as both.
- A plant's stored text ends with the page's own line, "From F28's review." (`idea_vals` in `factory_dashboard/sheet.py`); it isn't the owner's words.

### Done when
- `idea_answers` writes one line per answer, `- f343/2, turned down: "not another gate" — <idea text>`, `- f343/2, turned down: no reason given — <idea text>` or `- f302/1, planted: <text>`, and "none yet" with none
- `REVIEW` shows them under "6. What next"'s instructions and asks the reviewer to weigh new ideas against them: a reason applies to ideas like it, not to a whole area, and never to a security finding
- the review job's prompt holds the answers of the project it reviews only
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: runner/review_job.py:129: imports runner.milestone inside a function (9 here, 7 allowed); it needs a planned move of the shared code
```
