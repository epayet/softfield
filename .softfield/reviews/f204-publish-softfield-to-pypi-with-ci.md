# Review: F204 A friend can install Softfield and use it on any project

**Status:** the five tickets added on 24 December are reviewed (round 1), ready for sign-off.

### In short
A friend can install Softfield from GitHub, hear of a new version, update, and see or change their settings, as planned.
The one thing left is their own install, start to finish. The card has no mock-up.

### 1. What changed
- **New versions:** `softfield` alone says when a newer one is out, and `softfield run` says it once a day. `softfield update` moves to it. Nothing installs itself.
- **Settings:** `softfield config` shows them in plain words, and `softfield config edit` opens and checks them. `softfield setup --again` asks the questions again and keeps the old file.
- **Not "Linux only" any more:** only `softfield service install` needs Linux with systemd. Elsewhere it writes nothing and says what to do instead. `softfield init` now announces the folder Claude asks about.
- **From the first review:** two commands install and configure Softfield, with Claude alone or with a local model, and a project can carry its own language guide.

### 2. How to test it yourself
1. On your own computer, run `softfield config` inside a project: it should show who does each job, your reserves and what that project replaces, and never your notifications' address.
2. Run `softfield update`: it should say you are on Softfield's main already, or that the dashboard moves to it.
3. Sign off, so GitHub gets the new main. On the Mac, run `uv tool upgrade softfield` one last time, then `softfield update`: it should say it was the newest already.
4. On the Mac, run `softfield setup --again` and press Enter at each question: your answers should stay, and it names the old file it kept.
5. Send your friend the repo's link and nothing else. They install it, set up one project and wait for its first card's plan.

### 3. Done when, as of now
- **Met:** an installed copy has `docs/workflow.md`, which its instructions cite.
- **Met:** a machine with Claude and no local model runs developer tickets, and waits at a usage limit without losing an attempt. Tests with a stand-in for Claude show it, not a real limit.
- **Your check:** the friend installs it from the README alone, sets up one project, and its first card is planned. An install on a Mac got as far as opening Claude; no job is known to have run there. `softfield update` has never run on a real install from GitHub: its tests use a stand-in for uv.

### 5. Decisions made along the way
- **`setup --again` lists the values you had changed instead of keeping them.** Your own tables (notifications, agents you added) are carried over; a changed reserve or role goes back to the default, shown with its old value. *The lead's plan for f204-14.*
- **`setup --again` puts the old file back if the new settings wouldn't load.** So a broken agent of your own stops it, and nothing changes. *The lead on f204-14.*
- **`softfield update` refuses any install that is neither from GitHub nor your own checkout.** It also never touches a git repo that happens to surround the install. *The lead on f204-12.*
- **The kept settings file is dated by your own day, not the UTC one.** You look for it by the date you ran the command. *The review.*
- **An expired Claude login holds a ticket as a usage limit does.** You are asked to log in, and no attempt is lost. *The first review.*

### 6. What next
- **Factory:**
  > When only Claude develops and the connection drops, make a developer ticket wait and try again a few times, as lead jobs do, instead of losing an attempt each time (`_develop` in runner/developer_job.py).
  > When someone picks their own opinions in `softfield setup`, write a short neutral engineering.md beside owner.md, because today my own taste in code still goes to all their jobs until they write one.
  > When check-all fails a lead ticket only on tests its changes can't reach, run those tests once more before blocking it, and say in the report that they fail now and then.
  > Simpler: in runner/templates/opencode.json, remove my own Ollama models, since each computer's settings now add the models they name, and let those settings say when a model reasons; it saves about 36 lines.
  > The dashboard says when a newer Softfield is out, with an Update button that updates it and restarts the runner and the dashboard, for people who installed it from GitHub and run it as services.
  > Add a `softfield report-problem` command that prints the version, what `softfield setup` finds, the settings as `softfield config` shows them and the last error, with names and paths removed, so my friend can paste it to me when something breaks.

### 7. Left for later
- PyPI, numbered versions, always-on services on a Mac, and the full tests on GitHub: worth it once more than one friend uses it (the card's "Later").
- When `setup --again` refuses a broken agent of your own, its message says to correct it, but also to run `setup --again`. Not worth a run.

### 8. How the work went
- All five new tickets passed at the first attempt. Two in a row each wrote their own function for the same job, showing a setting as the file writes it, and the first got dates and dotted names wrong. The review kept the right one.
- The first real install, on a Mac, found in minutes what reading the code had not: Claude's question about an unknown folder, and no way to update or see the settings.

### 9. What clogged the factory line
- On 24 December, the card's last two tickets of the first round waited about 7 hours behind a dashboard test that fails now and then. The suggestion above to run such tests once more is the fix.

<!-- runner report -->
<!-- /runner report -->
