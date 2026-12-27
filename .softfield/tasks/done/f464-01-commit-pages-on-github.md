---
id: f464-01-commit-pages-on-github
milestone: f464-i-want-to-be-able-to-7
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/push.py
tests:
  - tests/runner/test_push.py
---

### Goal
Given a project's checkout and some commits, the runner's push module says which of them are on GitHub and at what address, so the dashboard can link them.

### Context
D3 in `.softfield/cards/f464-i-want-to-be-able-to-7.md`.
- `runner/push.py`: add `commit_pages(repo, commits, run=run_bounded) -> dict[str, str] | None`, beside `def remote_of`, with the module's `_git` and `REMOTE`. The main branch is `project_main(repo)`, as in `def push_signed_off`.
- The address is `https://github.com/<owner>/<repo>/commit/<full sha>`. `origin` can be written `git@github.com:owner/repo.git`, `ssh://git@github.com/owner/repo.git` or `https://github.com/owner/repo`, with or without `.git`; an `https` one can carry a user or a token before the `@`, which never reaches the address.
- "On GitHub" means reachable from the local `refs/remotes/origin/<main>`, which the runner's push moves. One `git rev-list <commits> --not refs/remotes/origin/<main>` lists what isn't there yet, for any number of commits.
- It is called while a page is drawn: no network (`ls-remote`, `fetch`), and it never raises for a git failure.

### Done when
- a pushed commit maps to its GitHub address, for each way of writing `origin` above; a token in the `origin` address is in none of them
- a commit made after the last push isn't in the dict
- no `origin`, an `origin` on another host (`github.com.example.org` too), no `origin/<main>` yet, or a commit git doesn't have: None, with no exception
- no commits: an empty dict, without asking git about commits
- ten commits cost no more git calls than one
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
