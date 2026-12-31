# ADR 71: pi, OpenCode and Copilot are Softfield's dependencies, updated every week

- **Status:** Proposed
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
- No attempt says which version it ran on, so a week's better or worse work can't be traced to an update.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **The three are Softfield's own dependencies:** a `package.json` and its `package-lock.json` in Softfield's repo name them and their versions. Not in any project's own files (ADR 41).
2. **Installed in one place of the factory's own,** `~/.local/share/softfield/tools`, from the lock: by `softfield setup`, by `softfield update`, and when `live` follows a merge that changed the lock. The factory uses these and falls back on the machine's when they aren't there. The owner's own copies are never touched.
3. ⚑ **Updated once a week,** at the runner's first pick of the week on Softfield, between tickets: the latest version of each goes into the lock as one commit to main. No test of its own: that commit passes the same checks as any other, and one that fails them isn't merged and is said on the desk. Other installs get the new versions with `softfield update`.
4. **A version is taken once it has been out three days** (npm's `min-release-age`). The runner installs these unattended on a machine logged in to Claude and GitHub, and a hijacked release is usually found and pulled within days.
5. **An install that fails changes nothing:** the new versions are installed beside the old and take their place only once complete. Offline, the week is skipped.
6. **Every attempt records the version of the program it ran in.** Going back is reverting the commit; a version written without a range in `package.json` stays there.
7. **Outside this:** Claude Code updates itself, and LM Studio is the owner's.

## Alternatives turned down
- **The latest installed straight into the tools folder, with no lock:** no weekly commit, but nothing in git says what ran, and other installs would each run something else.
- **A weekly `npm install -g`:** least work, but it changes the owner's own copies and is lost with a new Node.
- **A trial of each version on a ticket before it is taken:** the owner turned it down (2026-12-31). A bad version shows in the attempts, and item 6 says which one it was.

## Consequences
- Node 22.19 or newer is needed for local models, not only OpenCode.
- A version that breaks a program in a way the checks don't see costs the attempts made until someone notices. The checks play a conversation to pi's extension; they run neither pi nor OpenCode with a model.
- The factory's OpenCode and the owner's share one database (`~/.local/share/opencode`). When the factory's is newer, the owner's own copy may need the same update to read it.
- One more commit, release and restart of the runner a week, about 500 MB of programs beside `live`.
