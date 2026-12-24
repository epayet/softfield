# Review: F121 Projects on any main branch, in any language

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- A repo on `master` (or any other branch) can be set up as it is: `softfield init` notes the branch it is on, and the factory branches from it, merges into it and pushes it.
- A project that isn't in Python can be built: its lint, its fixes, its tests and "your tests fail without your change" are its own commands, from its `.softfield/project.toml`.
- How to write Python now lives in one shared guide that every Python project's developers and lead read; another language gets its own guide.
- Your four projects need no change: the defaults are the commands they already ran.

### 2. How to test it yourself
1. Take a small JavaScript repo with a lint and a test command, on any branch, and run `softfield init` in it from a terminal.
2. Follow the setup with Claude: it writes the project's commands in `[checks]` and a JavaScript guide in the project.
3. Run `softfield doctor` there: it should pass, and say "everything committed, on" your branch.
4. Put a mistake in a check (`test = "npm test"`, without the brackets) and run `softfield doctor` again: it names the line that is wrong. Undo it.

### 3. Done when, as of now
- **Met:** a test project on `master` whose checks are plain shell commands passes `check-all` and every gate, all run for real.
- **Met:** the same project is stopped where it should be: a bad lint stops at the lint gate, and a test that proves nothing stops at "tests fail on main".
- **Your check:** a small JavaScript repo is set up with `softfield init`, and `softfield doctor` passes on it. No JavaScript project exists here yet, so nothing real has used the new settings.

### 5. Decisions made along the way
- **A project with a mistake in its checks is skipped, with a line saying why.** Before, it loaded, then the mistake stopped the runner for every project at that project's first ticket. *The review.*
- **A branch that changes `project.toml` isn't auto-formatted.** The format commands run before the protected files are checked, so a developer could have made the runner run any command. *The lead on f121-02.*
- **A check command that starts with a wrapper (`env`, `timeout`) is allowed to jobs only as written in full.** Its first word alone would have let a job run anything, git included. *The review.*
- **A project started from the Projects page still has to be in Python.** Its setup job may run only `uv`, git and `softfield` commands (ADR 48), so another language is set up from a terminal. *The lead on f121-05.*

### 6. What next
- **Factory:**
  > Let a project started from the Projects page be in another language than Python: when the form names one, its setup job may also run that language's own tools (npm and npx for JavaScript), still never docker.
  > When `softfield init` sets up an existing repo, say which branch the factory will work on and ask before taking one that isn't main or master, so a feature branch I happened to be on never becomes the project's main.
  > In runner/gitops.py, the count of code lines leaves out only `tests/`: leave out the project's own test files (`[checks] test_files`) too, so a JavaScript project's tests in `src/` don't count as code in its reports.
  > `softfield look page` stops at 40,000 characters, so a review can't read the lower half of the Memory page: let it start from a heading or a position.
  > Simpler: in runner/config.py, six functions (project_name, project_main, project_stacks, project_checks, project_shots, project_run) each open and parse project.toml with their own error handling; one helper that returns a table saves about 20 lines.

### 7. Left for later
- A few prompts still say "main" to a project on another branch (a developer's "reset to main", the planner's "never touch main"). The commands themselves use the right branch, so nothing goes wrong.
- The one-test-file-per-module rule, the weak-test patterns and the translations check stay for Python only, as the plan says (D5).

### 8. How the work went
- All six tickets passed at the first attempt, about 40 minutes of work in all, because the plan named each command and its default word for word.
- The last build ticket (f121-05) used the new settings on a real non-Python project and found three gaps the first four had left. A plan that changes a setting read in many places is worth ending with such a ticket.
- The tests tried a broken setting on one project at a time, so none saw it stop the others.
  > Remember (softfield): A new project setting is tested with a mistake in it while another project has work, because one project's mistake must never stop the others.

<!-- runner report -->
<!-- /runner report -->
