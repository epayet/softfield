# Milestone F426: softfield init asks before taking a branch that isn't main or master

> **State:** done · **Area:** factory · **Origin:** review · **From:** F121 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f426-when-softfield-init-sets-up-an-start`. Report: [`.softfield/reviews/f426-when-softfield-init-sets-up-an.md`](../reviews/f426-when-softfield-init-sets-up-an.md).
> Planted by the owner on 2026-12-24.

## Notes
When `softfield init` sets up an existing repo, say which branch the factory will work on and ask before taking one that isn't main or master, so a feature branch I happened to be on never becomes the project's main. From F121's review.

## Plan (lead, 2026-12-24)

**Expected outcome.** `softfield init` never makes a branch the project's main without the owner knowing: on `main` or `master` it says which one it took, on any other it asks first, and No leaves the repo untouched.

**Done when.** In a repo on `my-feature`, `softfield init` names that branch and asks; Enter writes nothing; `y` sets the project up on it. In a repo on `master` there is no question, and the output says the factory works on `master`.

**To test.** In a throwaway repo with one commit: `git checkout -b my-feature`, `softfield init --no-claude`, press Enter, and `git status` and `git log` show nothing new. Again with `y`: `.softfield/project.toml` says `main = "my-feature"`.

### Decisions
- **D1. Any branch but `main` and `master` is a question, and Enter means no.** It changes F121 D1, which took the branch the repo was on without a word. No: nothing is written or committed, and the message says to check the main branch out and run `softfield init` again. `init` never switches branches itself.
- **D2. The question names what it knows:** the branch the repo is on, that the factory's commits would land there, and `main` or `master` when the repo has one of them too (the sign of a feature branch).
- **D3. No terminal, no guess** (as F136 D4): `softfield init --main <branch>` answers without a question, and must name the branch the repo is on. Without a terminal and without the flag, `init` stops and names the flag.
- **D4. No question when it was settled before:** a `.softfield/project.toml` already there that names the branch, a new folder, a repo with no commit yet.
- **D5. `init` always says the branch** once it has set a folder up, `main` included.
- **Builds on** `setup._main_here` and the `confirm` callable `init` already takes (F136). Nothing becomes removable.

### Tickets
| Ticket | What | Waits for |
|---|---|---|
| f426-01-init-asks-before-another-branch (lead: `runner/` is protected) | D1–D5, and the README's lines | — |

### Found (2026-12-24)
- `setup._main_here` (`runner/setup.py`) returns `git.current_branch()` whatever it is; it refuses only a detached HEAD, a dirty tree, or a kept `project.toml` naming another branch. `cli._machine_command` never prints the branch.
- What it costs today: `project.toml` gets `main = "<feature>"`, and the factory branches from it, merges into it and pushes it. `doctor` then reads "everything committed, on <feature>" as fine.
- `README.md` says the branch you are on is taken: it changes with the ticket.
- `setup.init` has two callers: `cli._machine_command`, and `start_project` (a new folder, always `main`, so never asked).
- bug-54 (init keeps a repo's own hooks) and f133-02 (init picks a series) change `init` too, in other lines: no order needed.
