# ADR 69: The Settings page can change every setting

- **Status:** Accepted (by the owner, 2026-12-29)
- **Date:** 2026-12-29
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 18](18-dashboard-writes.md) items 2 and 3, for settings only: what a request may change, and from which device. Drops the conclusion of [F204](../cards/f204-publish-softfield-to-pypi-with-ci.md) ("a settings page on the dashboard: it has no login, and the file says which commands run").
- **Evidence:** the owner, 2026-12-29, on F474: "I don't believe in shown only, make able to change everything."

## Context
- Two files hold the settings: this computer's `~/.config/softfield/factory.toml`, for every project, and each project's `.softfield/project.toml`, in its repo.
- They hold commands the runner runs (`[checks]`, `[shots]`), programs (an agent's `harness`), addresses and folders. Whoever sets those decides what runs on this computer, as the owner's user.
- The dashboard has no login (ADR 18 item 3). Anyone on the Wi-Fi can already approve a plan, so an agent writes and runs code. That takes a plan, an agent and its checks, and leaves a thread. A command in a settings file runs at the next check, with none of that.
- The notification address is the only lock on what the notifications show (ADR 31 item 5).

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **Every setting can be changed on the page:** the usual ones as lists and boxes, and each of the two files whole, as text, as the Memory page does for its files.
2. ⚑ **What can start a program or say where files go changes only in a browser on this computer:** both files as text, the local model's address and name, the database, its copies and the projects' folder. Everywhere else (a phone, another computer) they are shown. Who does each job, Claude's marks, the thinking effort and the daily update change from any device. The dashboard's server checks where the request comes from; the page only shows it.
3. **The runner writes, and a bad change never stays.** It reads the new file back as it would at a start; if that fails, the old file returns, and the page says why.
4. **The notification address is never shown,** in a box, a file's text, a result or a stored request. A new one can be typed over it, on this computer.
   - **Amended by the owner, 2027-01-02 (F474):** the page shows it, from any device, in its box and in the file's text, because the owner copies it from there. It still changes only on this computer, and stays out of results, notifications, what `softfield look page` prints for an agent and, once a request is applied or refused, its stored value.
5. **The owner's own change needs no ADR.** The notes "changing caps needs an Accepted ADR" in the files hold for agents, not for the owner on this page.
6. **A project's name and card letters stay out:** its history is kept under them, so a new name would start an empty project.

## Alternatives turned down
- **Everything from any device:** one check less to build. The cost is that any device on the Wi-Fi, a guest's phone or a hacked camera, could set a command that runs on this computer.
- **A closed list, the rest shown only** (this card's first plan): turned down by the owner.
- **A login:** it would protect the whole dashboard, not only this page, and is a card of its own.

## Consequences
- From a phone, a few rarely changed settings can only be read.
- A project's file is committed on its main by the runner, as project.md is.
- A valid but unwise value (a test command that checks nothing) is accepted: the page checks that a file loads, not that it is wise.
