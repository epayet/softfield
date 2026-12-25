# Review: F429, Restart the dashboard after a reinstall, on uv.lock's versions

- **Status:** review round 1 done on 2026-12-25; four findings: two fixed by the review, one left for you to plant, one noted; ready for your sign-off.

## Sign-off sheet

### In short
After a merge that changes Softfield's dependency files, the reinstall takes the tested versions and the dashboard's service restarts by itself.
It matches the plan (no mock-up). The real reinstall hasn't run yet: only the tests have, with stand-ins for its commands.

### 1. What changed
- The reinstall takes the versions in `uv.lock`. Your installed copy shows why: it has uvicorn 0.58.0, and the tests run on 0.54.0.
- It also uses the tests' Python, 3.13. Your installed copy is on 3.14, which Softfield says it doesn't support.
- After a reinstall that worked, the dashboard's service restarts, and its pages are away for a few seconds. A service you stopped stays stopped.
- A failed export, reinstall or restart is one line in the runner's log, and the runner goes on. A missing `uv` no longer risks stopping it.

### 2. How to test it yourself
1. Nothing shows today: the reinstall runs only when a merge changes `pyproject.toml` or `uv.lock`, and this card changed neither.
2. After the next merge that does, keep the dashboard open on your phone: its pages go away for a few seconds and come back without you.
3. Look in the runner's log for that moment: no line says "softfield's reinstall failed" or "the dashboard's restart failed".

### 3. Done when, as of now
- **Met:** the reinstall is told to use the versions in `uv.lock` (tests).
- **Met:** after a reinstall that worked, the dashboard's service restarts, when it is installed and running (tests).
- **Met:** no failure of the export, the reinstall or the restart stops the runner; each is one line in its log (tests, two of them added by the review).
- **Met:** the full test suite, the lint check and the type check pass, with the review's fixes in.
- **Your check:** the first real reinstall, as in item 2. Until then your installed copy keeps its newer versions.

### 5. Decisions made along the way
- **The reinstall also names the Python version, from `.python-version`.** The lock is made for 3.13, and uv had put the tool on 3.14. Without that file, nothing is installed and the log says so. *The review.*
- **A missing command is looked for before it is run.** Otherwise the log would get a long error trace in place of one line. *The lead, on f429-01.*

### 6. What next
- **Factory:**
  - A small fix:
    > When Softfield's reinstall fails, nothing tries it again until another merge changes the dependency files, because update_live in runner/loop.py has already moved the live copy; remember the failure, try again at a later pick, and show it under Needs you.
  - Older complexity:
    > Simpler: runner/loop.py builds the same "[time] [runner] …" console line by hand in six places; make them one small function, about 6 lines less.
  - A feature idea:
    > Show me on the dashboard when the installed Softfield runs on other versions than uv.lock's, Python included, with a button that reinstalls it.

### 8. How the work went
- The tests replace `uv` and the service command with stand-ins, so they couldn't show the wrong Python. Reading the versions really installed on this computer did.

<!-- runner report -->
<!-- /runner report -->
