# F373 review: The review runs a project's end-to-end tests with the project's own command

- **Status:** done, signed off by the owner on 2026-12-19.

**Status:** review round 1 done. One should-fix (a missing test) and two nits, all fixed by the review. Ready for sign-off.

### 1. What changed
- A project now says how its end-to-end tests run, in `.softfield/project.toml` beside the folders: `e2e_command`. A review no longer forces pytest-playwright's `--browser` and the `e2e` marker on a project whose tests don't take them, which is what stopped video-game-guide's first review.
- Coucou and every project already in the factory run exactly as before: without the setting, the review runs the old line. A new project starts with plain `uv run pytest -q`.
- When the end-to-end tests fail, the evidence's first line is now the command that was run, so the stop shows which flag the project refused.

### 2. How to test it yourself
1. On your phone, open the next milestone review of Coucou: its end-to-end tests run and pass as before.
2. Set up a new project from the dashboard; its `.softfield/project.toml` has `e2e_command = ["uv", "run", "pytest", "-q"]` under `e2e`, with a line saying to add the project's own flags.
3. On video-game-guide, add `e2e_command = ["uv", "run", "pytest", "-q"]` under `[checks]`; its next review runs its end-to-end tests instead of stopping before them.
4. If a review does stop on "end-to-end tests fail on staging", open its evidence: the first line is the command it ran.

### 3. Done when, as of now
- **Met:** `e2e_command` is read from `[checks]` as a list of words; without it the old line runs; a single string, an empty list or anything else is refused with a clear error.
- **Met:** the review runs the project's command with its end-to-end folders after it, never through a shell, and its output starts with that command; with no folders named it still passes and runs nothing.
- **Met:** a new project's `project.toml` writes the plain line with its comment, and the setup instructions name the setting (the review added the test that checks the template).
- **Met:** the tests pass (4,872 runner and dashboard tests after the review's fixes), and fail without the change.
- **Your check:** video-game-guide's next review runs its end-to-end tests once its `project.toml` names its command.

### 5. Decisions made along the way
- **A bad `e2e_command` stops every command that reads `[checks]`, not only the review.** It is read with the other checks, the same way a bad `test_workers` already is, so a typo shows at the next `check-all` rather than at the review hours later. *The lead, on f373-01.*

### 6. What next
- **Factory:**
  > A project's own project.toml should get its e2e_command in the same terminal session that adds its first end-to-end tests, so video-game-guide's next review doesn't stop on the old browser flags.
  > When a review stops on failing end-to-end tests, the desk item should show the command it ran (the first line of its evidence) so I can see the refused flag without opening the file.

### 8. How the work went
- One lead ticket, merged on its first attempt in about 4 minutes. The ticket's tests checked the reading and the run but not the template line, the part that actually helps a new project; the review added it and fixed the review trigger in `docs/workflow.md`, which still named `pytest -m e2e`.
  > Remember (engineering): when a ticket changes a template that new projects start from, a test reads a project made from it, because a template line nothing loads can break unnoticed.

<!-- runner report -->
<!-- /runner report -->
