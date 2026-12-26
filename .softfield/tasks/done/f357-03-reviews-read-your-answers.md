---
id: f357-03-reviews-read-your-answers
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 3
depends_on: [f357-01-turn-down-request, f357-05-move-the-idea-request-kinds]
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
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Done when, D4, D5, D7).
- **The work was done once:** `git show 4d775b40421b` has it, tests included. Every check passed but `imports`, for its two imports of `runner.requests` inside functions. Start from it, with the two changes below.
- **Change 1, the imports:** f357-05 put `PLANT`, `TURN_DOWN` and `TURNED_DOWN` in `runner/planner.py`, which imports nothing that leads back to `runner/review_job.py`. Import them from there, at the top.
- **Change 2, the page's own line:** a plant's stored text holds "From F28's review." (`idea_vals` in `factory_dashboard/sheet.py`), which isn't the owner's words. The first version removed it only at the very end; the owner may write on after it, so remove it wherever it stands, as `_sent_words` in `factory_dashboard/sheet.py` does.
- `idea_answers(conn, project) -> str` stays in `runner/review_job.py`, and `runner/milestone.py` fills the brief's `{answers}` with it.
- An open request counts as an answer; a refused one doesn't. The latest answer to an idea decides, so an idea is never listed as both.

### Done when
- `idea_answers` writes one line per answer, newest first, at most 20: `- f343/2, turned down: "not another gate" — <idea text>`, `- f343/2, turned down: no reason given — <idea text>` or `- f302/1, planted: <text>`, and "none yet" with none
- a plant with words after "From F28's review." keeps those words and loses that line
- `REVIEW` shows them under "6. What next"'s instructions and asks the reviewer to weigh new ideas against them: a reason applies to ideas like it, not to a whole area, and never to a security finding
- the review job's prompt holds the answers of the project it reviews only
- `runner/review_job.py` has no more imports inside functions than on main
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: runner/review_job.py:129: imports runner.milestone inside a function (9 here, 7 allowed); it needs a planned move of the shared code
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
