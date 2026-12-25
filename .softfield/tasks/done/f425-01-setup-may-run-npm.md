---
id: f425-01-setup-may-run-npm
milestone: f425-let-a-project-started-from-the
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/planner_job.py
  - runner/instructions/bootstrap.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_prompts.py
---

### Goal
The job that sets up a project started from the Projects page can set one up in JavaScript: it may run `npm` and `npx`, and its guide says how.

### Context
Read `.softfield/adr/65-a-page-started-project-may-be-in-javascript.md`. Then `SETUP_COMMANDS` and `def run_setup` in `runner/planner_job.py`, and "A new project", "Both" and "From the Projects page" in `runner/instructions/bootstrap.md`, which is pasted whole into the job's prompt.
- The commands are fixed for every setup job: nothing reads a language out of the form.
- `SETUP_TOOLS` in `tests/runner/test_loop.py` pins the exact list; `def test_bootstrap_has_the_projects_page_section_and_the_stack_step` in `tests/runner/test_prompts.py` is the example for the guide's words.
- npm's `ignore-scripts` (https://docs.npmjs.com/cli/v11/using-npm/config): when true, npm doesn't run packages' scripts, while `npm run`, `npm test` and `npm start` still run the script they name, without its pre- and post-scripts.
- Jobs work in the project's own folder on a branch, so an ignored `node_modules/` stays there between jobs. The pictures' "before" copy is a separate worktree without it (`runner/shots.py`), so a JavaScript project's `[shots] prepare` installs its packages first.

### Done when
- a setup job's allowed commands are today's plus `npm` and `npx`, and still hold no `docker`, `softfield accept` or `softfield create`
- the comment above `SETUP_COMMANDS` names ADR 65 beside ADR 48
- the guide's "From the Projects page" section says:
  - the page can set up Python and JavaScript; any other language is set up in a terminal with `softfield init`, and the reply says so as a `question` point with the nearest stack the page can do, rather than handing over checks that never ran
  - for JavaScript, `npm --version` comes first; when it fails, install nothing and ask the owner (install Node, or another stack)
  - for JavaScript, a committed `.npmrc` with `ignore-scripts=true` comes before the first install, `package-lock.json` is committed, `node_modules/` is in `.gitignore`, and `[shots] prepare` runs `npm ci`; a package that needs its install script is named in ADR 00
  - `npm publish` and `npm login` are never run
- the terminal path's words in the guide still say any language works
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
