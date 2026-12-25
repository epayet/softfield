---
id: f426-01-init-asks-before-another-branch
milestone: f426-when-softfield-init-sets-up-an
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/setup.py
  - runner/cli.py
  - README.md
tests:
  - tests/runner/test_setup.py
---

### Goal
`softfield init` on an existing repo asks before it takes a branch other than `main` or `master` as the project's main, and always says which branch the factory will work on.

### Context
Read D1 to D5 in `.softfield/cards/f426-when-softfield-init-sets-up-an.md`. Then `_main_here` and `init` in `runner/setup.py`, and the `init` branch of `_machine_command` with its arguments in `runner/cli.py`.
- `init` already takes `confirm`, which is `input` in a terminal and None without one: ask through it, as a `[y/N]` question. The new flag is `--main <branch>`, a new optional argument of `init`.
- The question comes after the checks `_main_here` makes today (no branch, a kept project.toml naming another, uncommitted changes), so nobody answers it only to be refused, and before anything is written, committed or changed in the database.
- `init` keeps returning `(origin, written)`; the command reads the branch to print with `config.project_main`.
- Existing tests to follow: `test_init_on_another_branch_makes_it_the_projects_main` and `test_init_without_a_terminal_or_a_flag_writes_nothing_and_exits_1` in `tests/runner/test_setup.py`.
- `README.md`, "Your first project", says the branch you are on is taken: make it say what `init` now does, `--main` included.

### Done when
- on a repo with commits on `my-feature`, `init` asks; the question names `my-feature`, says the factory's commits land there, and names `main` or `master` when the repo has that branch too
- `y` or `yes` sets the project up with `main = "my-feature"` in its project.toml; Enter or anything else refuses, saying to check the main branch out and run `softfield init` again, and leaves the same commit, no `.softfield` folder and the database as it was (an old entry under `--previous fresh --yes` included)
- without a terminal, the same repo is refused with exit code 1 and a message naming `softfield init --main my-feature`; with that flag it is set up with no question
- `--main` naming another branch than the one the project would get is refused before anything is written, a new folder included
- no question on `main`, on `master`, in a new folder, in a repo with no commit yet, or when a kept project.toml already names the branch
- after a setup, the command's output says which branch the factory works on, `main` included
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
