# Milestone F373: The review runs a project's end-to-end tests with the project's own command

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f373-a-new-project-s-setup-should-start`. Report: [`.softfield/reviews/f373-a-new-project-s-setup-should.md`](../reviews/f373-a-new-project-s-setup-should.md).
> Planted by the owner on 2026-12-08.

## Notes
A new project's setup should make its end-to-end tests accept the review's --browser and e2e options (video-game-guide's first review stopped on it), or the review should only pass them when the project accepts them.

## Plan (2026-12-08, planning room)
- **Why, from the code:** `runner/loop.py` `run_e2e` always runs `uv run pytest -q -m e2e --browser chromium --browser webkit <folders>`. `--browser` is pytest-playwright's option and `-m e2e` needs a registered marker under `--strict-markers`: Coucou's shape, written into the runner. A project whose end-to-end tests are built another way fails before one test runs. Video-game-guide's M1 review stopped on it at 08:12 today ("end-to-end tests fail on staging", desk item 652), and was unblocked by hand at 14:55.
- **Neither of the owner's two options, a third:** the setup can't do it, because a new project's skeleton has no end-to-end tests (bootstrap.md: nothing of the idea); they come with a later card. Probing the project ("does pytest know `--browser`?") guesses. The project says how its end-to-end tests run, in its own `project.toml`, beside the folders it already names.

## Decisions
- **D1: `[checks] e2e_command`, an argv list**, the folders appended after it, as F121 D2 shapes the other commands. `config.Checks.e2e_command`; `run_e2e` runs it instead of building its own line.
- **D2: a missing key keeps today's line** (`uv run pytest -q -m e2e --browser chromium --browser webkit`), so Coucou and every project already in the factory run exactly as before. `E2E_BROWSERS` stays only as that default.
- **D3: new projects get the plain line written out**: `runner/templates/project.toml` gets `e2e_command = ["uv", "run", "pytest", "-q"]` under `e2e`, with a comment: the command that runs the folders in `e2e`; add the project's own flags (browsers, markers) when its tests take them. bootstrap.md "Both" step 1 names the key.
- **D4: the output names the command.** `e2e.txt` (the stop's evidence) starts with the line that was run, so the next stop says which flag the project refused.
- **Builds on:** `[checks]` and `project_checks`; F121, Projects not on main or not Python, D2's argv shape. **Makes removable:** the hard-coded line becomes the missing-key default only; nothing to remove.

## Tickets
| Ticket | Who | Waits for |
|---|---|---|
| f373-01-e2e-command-from-project | lead (`runner/**` is protected) | |
