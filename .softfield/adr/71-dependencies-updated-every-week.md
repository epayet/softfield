# ADR 71: Softfield's dependencies, the coding programs included, are updated every week

- **Status:** Accepted (by the owner, 2026-12-31)
- **Date:** 2026-12-31
- **Deciders:** project owner (accepts), Claude (drafts)
- **Builds on:** [ADR 30](30-many-projects-one-factory.md) item 5: Softfield runs from `live`, which follows main and reinstalls when the dependencies changed.
- **Evidence:** the owner's machine on 2026-12-31, and pi's change list.

## Context
- The factory runs whatever version of each program the machine happens to have, installed by hand, and nothing updates them:

| Program | Installed by | Here | Latest |
|---|---|---|---|
| pi | npm, global | 1.8.0 | 1.12.0 |
| OpenCode | its own installer | 1.18.32 (September) | 1.19.6 |
| Copilot | npm, global | 1.0.89 | 1.0.129 |

- It costs. pi 1.9.1 (10 December) fixed Qwen4 "skipp[ing] reasoning on about half of its agent turns", the fault two nights of tests here tried to work around on 1.8.0.
- npm's global programs belong to one Node version's folder: a newer Node loses them.
- Softfield runs on Python 3.14 here and its tests run on 3.13: it was installed before the tests' version was fixed. On 3.14 with the newest packages all 7,101 tests pass (2026-12-31); only the formatter asks for changes.
- No attempt says which version it ran on, so a week's better or worse work can't be traced to an update.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **The three are Softfield's own dependencies:** a `package.json` and its `package-lock.json` in Softfield's repo name them and their versions. Not in any project's own files (ADR 41).
2. **Installed in one place of the factory's own,** `~/.local/share/softfield/tools`, from the lock: by `softfield setup`, by `softfield update`, and when `live` follows a merge that changed the lock. The factory uses these and falls back on the machine's when they aren't there. The owner's own copies are never touched.
3. ⚑ **Everything is updated once a week,** at the runner's first pick of the week on Softfield, between tickets: the three programs, Softfield's Python packages (`uv.lock`), and Node, Python and uv themselves (uv: the owner's yes on 2026-12-31), each to its latest (Node's latest long-term version). It goes to main as one commit.
4. **The tests run at every update** (the owner, 2026-12-31): the full `check-all`, on the new versions, before the commit reaches main. The Overview then says what was updated, until the owner presses Got it (the owner, 2027-01-02). When they fail, nothing is updated and the desk says which check failed. Other installs get the new versions with `softfield update`.
5. **No Node or Python of the machine's is used:** uv brings the Python that `.python-version` names, for the tests and the running copy alike, 3.15 to begin with (3.15.3 is the latest, and every check passes on it). Softfield downloads the Node that `.node-version` names from nodejs.org into the tools folder, its checksum verified, 26 to begin with. A project's own Node and Python stay its own.
6. **A package is taken once it has been out three days,** by npm's and uv's own settings (`min-release-age=3` in `.npmrc`, `exclude-newer = "3 days"` in `pyproject.toml`) and nothing of ours: Node and Python have no such setting, so they don't wait (the owner, 2026-12-31). The runner installs these unattended on a machine logged in to Claude and GitHub, and a hijacked release is usually found and pulled within days.
7. **An install that fails changes nothing:** the new versions are installed beside the old and take their place only once complete. Offline, the week is skipped.
8. **Every attempt records the version of the program it ran in.** Going back is reverting the commit; a version written without a range in `package.json` stays there.
9. **Outside this:** Claude Code updates itself, and LM Studio is the owner's.

## Alternatives turned down
- **The latest installed straight into the tools folder, with no lock:** no weekly commit, but nothing in git says what ran, and other installs would each run something else.
- **A weekly `npm install -g`:** least work, but it changes the owner's own copies and is lost with a new Node.
- **A trial of each version on a ticket before it is taken:** the owner turned it down (2026-12-31). A bad version shows in the attempts, and item 8 says which one it was.
- **A Docker image for the factory:** the same versions everywhere, but it would have to be let into nearly all of the machine: the projects' folders, git's and Claude's logins, LM Studio, the services, and Docker itself, which the factory uses to run the projects' apps. Item 5 gives the same versions without that.
- **nvm:** it fits a person's terminal, not a service, and other owners may not have it.

## Consequences
- A version that breaks a program in a way the checks don't see costs the attempts made until someone notices. The checks play a conversation to pi's extension; they run neither pi nor OpenCode with a model.
- The factory's OpenCode and the owner's share one database (`~/.local/share/opencode`). When the factory's is newer, the owner's own copy may need the same update to read it.
- One more commit, release and restart of the runner a week, about 1 GB of programs beside `live` for each of the two sets kept.
