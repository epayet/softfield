---
id: f464-02-code-fold-on-the-conversation
milestone: f464-i-want-to-be-able-to-7
difficulty: 3
depends_on: [f464-01-commit-pages-on-github]
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/thread.py
  - factory_dashboard/templates/_partials/code_part.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
The review on a card's conversation has a closed "Code" fold: the lines the milestone added and removed, and its commits, each linked to GitHub when it is there.

### Context
The picture to build is Proposed in `.softfield/cards/f464-mockup/code-and-commits.html`, its first part (without the blue marks and notes; the fold is closed when the page opens). Read D1 to D5 in `.softfield/cards/f464-i-want-to-be-able-to-7.md`.
- `factory_dashboard/sheet.py`: add the dataclass `CodePart` (added, removed, its rows, and whether some row still waits for its link) and `code_part(conn, project, repo, key)`, key being the card's full key. f464-03 calls it for the card's page, so it knows nothing about the conversation.
- A row is a ticket with a `commit` and a counted `code_added`, in ticket order: `def code_lines` in `factory_dashboard/queries.py` shows the columns and the join, and its total must equal the rows' sum.
- The addresses come from `commit_pages` in `runner/push.py` (f464-01): full sha to address, None when the project isn't on GitHub. `repo` is None for a project with no checkout: no links then.
- `factory_dashboard/thread.py` already has the page's `repo` and its `review`, whose `key` is the full key. The fold goes in `factory_dashboard/templates/thread.html`, a `details class="part"` between How to test and Ideas from this review.
- The fold's inside is `factory_dashboard/templates/_partials/code_part.html`, which f464-03 includes too: name its classes for the part, not for the page. `.codebar` and `.codenote` are in `factory_dashboard/static/dashboard.css`, and the `code_row` macro in `factory_dashboard/templates/milestone.html` shows how the bar is drawn. Tokens only, no status colour.
- The links to GitHub open in a new tab, as the `live` link in `factory_dashboard/templates/milestone.html` does.

### Done when
- the closed fold reads "Code +257 −81 · 5 commits" ("1 commit" for one; thousands with a comma)
- open, it shows the total with its net, the bar, the note "added, removed: tests, docs and Markdown left out", then a row per commit: the ticket's name linked to its page, the commit's first 7 characters, its own lines
- a commit on GitHub reads "70b32f8 on GitHub ↗" and links to its address; one that isn't there yet shows its 7 characters with no link, and the line "Each commit links to GitHub once a sign-off has pushed it." comes under the list
- with no GitHub `origin`, or no checkout: the same list, no link, and no word about GitHub
- with no counted ticket: no fold. Added and removed both 0: the fold, without the bar
- another project's card with the same key adds nothing to the numbers
- on a phone (390 px) a long ticket name wraps and nothing scrolls sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 9071
gate_failures: ['mypy', 'task-tests']
tokens: 17262741
```
