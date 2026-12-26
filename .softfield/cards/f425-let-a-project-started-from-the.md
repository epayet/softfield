# Milestone F425: A project started from the Projects page can be in JavaScript

> **State:** done · **Area:** factory · **Origin:** review · **From:** F121 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f425-let-a-project-started-from-the-start`. Report: [`.softfield/reviews/f425-let-a-project-started-from-the.md`](../reviews/f425-let-a-project-started-from-the.md).
> Planted by the owner on 2026-12-24.

## Notes
Let a project started from the Projects page be in another language than Python: when the form names one, its setup job may also run that language's own tools (npm and npx for JavaScript), still never docker. From F121's review. -- why never docker? are projects using python only when being created atm?

## Plan (lead, 2026-12-24)

**Expected outcome.** A project started from the Projects page can be in JavaScript, whether the
form asks for it or the lead recommends it.

**Done when.** On `/projects`, start a small project with "Built with: JavaScript, Vite". Its first
card's thread comes back with ADR 00 and a JavaScript skeleton whose checks pass; approving ADR 00
adds it to the factory, and Run opens its page.

### Decisions
- **D1. `npm` and `npx` for every setup job** ([ADR 65](../adr/65-a-page-started-project-may-be-in-javascript.md)
  item 1), not only when the form names a language. Builds on `SETUP_COMMANDS`
  (`runner/planner_job.py`); no setting added, nothing made removable.
- **D2. Install scripts off,** by a committed `.npmrc` in the project (ADR 65 item 2).
- **D3. The JavaScript guide is written by the first such setup,** in the project's
  `.softfield/stacks/javascript.md`, as `bootstrap.md` already asks (F121 D7, F204 D7).
- **D4. Never Docker** (ADR 46 item 7) stays.

### Tickets
| Ticket | Who | What |
|---|---|---|
| f425-01-setup-may-run-npm | lead (`runner/` is protected) | D1, D2, and the guide's words |

### Found on 2026-12-24
- `SETUP_COMMANDS`: `uv`, git status/diff/log/add/commit, `softfield check-all`, `softfield doctor`,
  `ss -ltn`. `uv` as a prefix allows `uv run <any program>`: the list is no sandbox.
- Page-started so far (`owner_requests`, kind `new_project`): waifu-gallery (FastAPI),
  duck-ascii-test (FastAPI), wardrobe-teller (Django), video-game-guide (plain HTML, CSS and
  JavaScript, Python checks), squash-coach (Django, asked for in the form). "Built with" was empty
  on the first three.
- The runner's service has the PATH it was installed with (`runner/setup.py`). Not checked: whether
  Node is on this machine and on that PATH; a planner job can't run it.
- Ruled out: reading the language from the form (free text, often empty); a mock-up (nothing on
  screen changes).
