# Review: F204 A friend can install Softfield and use it on any project

- **Status:** done, signed off by the owner on 2026-12-26.

**Status:** the three tickets built after your messages of 25 December are reviewed (round 1), ready for sign-off.

### In short
A friend can install Softfield from GitHub, choose who leads, who codes and where projects go, then update it and change settings, as planned.
What is left is their own install, start to finish. The card has no mock-up.

### This round
- **"It doesn't seem that on setup it asks what model to use as lead with what thinking effort and what model to use at dev":** `softfield setup` now asks all three: Opus or Sonnet as lead, Claude Code's own effort or low to max, then Sonnet, Opus or a local model for the code. It ends by saying what you chose. To test it, do step 1 below, then step 2 for the effort in a real job. Tickets: f204-15-an-agents-thinking-effort, f204-16-setup-asks-who-leads.
- **"I don't think the place where new projects go is configured or asked either":** it is now setup's last question. The answer is written in the settings file and shown by `softfield config`. It is for projects started from the dashboard; `softfield init` still uses the folder you run it in. To test it, do step 1 below. Ticket: f204-17-setup-asks-where-new-projects-go.

### 1. What changed
- **Setup asks six questions instead of three:** who leads, how hard it thinks, who writes the code, whose opinions, where the database's copies go, and where new projects go. Enter at each one keeps the usual choice.
- **Any Claude agent can have a thinking effort:** one `effort` line in the settings, passed to each of its jobs. A wrong level is refused when the settings load, never ignored.
- **From the second review:** `softfield` says when a newer version is out and `softfield update` moves to it; `softfield config` shows the settings and `softfield config edit` opens them; `softfield setup --again` asks again and keeps the old file.
- **From the first review:** two commands install and configure Softfield, with Claude alone or with a local model, and a project can carry its own language guide.

### 2. How to test it yourself
1. On your own computer, run `SOFTFIELD_CONFIG=/tmp/softfield-try/factory.toml softfield setup`. It asks all six questions and writes to that folder only, so your real settings stay as they are. Then run `SOFTFIELD_CONFIG=/tmp/softfield-try/factory.toml softfield config`: it should show your answers.
2. Run `softfield config edit`, add `effort = "high"` under `[agents.claude-opus]`, and restart the runner. The next Opus job should finish normally. Remove the line afterwards if you don't want it.
3. Sign off, so GitHub gets the new questions. On the Mac, run `softfield update` (or `uv tool upgrade softfield` if it doesn't know that command). It should say which version it moved to.
4. On the Mac, run `softfield setup --again`: your present answers should be the defaults, and it names the old file it kept.
5. Send your friend the repo's link and nothing else. They install it, set up one project and wait for its first card's plan.

### 3. Done when, as of now
- **Met:** an installed copy has `docs/workflow.md`, which its instructions cite.
- **Met:** a machine with Claude and no local model runs developer tickets, and waits at a usage limit without losing an attempt. Tests with a stand-in for Claude show it, not a real limit.
- **Your check:** the friend installs it from the README alone, sets up one project, and its first card is planned. An install on a Mac got as far as opening Claude; no job is known to have run there.
- **Your check:** a real job runs with a thinking effort set. Claude Code documents the option but doesn't say outright that it works in jobs without a terminal, and no job here has used it yet.
- **Your check:** `softfield update` works on a real install from GitHub. Its tests use a stand-in for uv.

### 5. Decisions made along the way
- **With `setup --again`, a new lead is offered the old lead's effort.** The question is how hard the lead thinks, whoever leads. The old lead's own effort line goes, and setup lists it. *The lead on f204-16.*
- **A database that can't be read never stops setup or `softfield config`.** The folder for new projects is then `~/projects`, unless the settings name one. *The lead on f204-17.*
- **`setup --again` lists the values you had changed instead of keeping them.** Your own tables (notifications, agents you added) are carried over; a changed reserve or role goes back to the default, shown with its old value. *The lead's plan for f204-14.*
- **`softfield update` refuses any install that is neither from GitHub nor your own checkout.** It also never touches a git repo that happens to surround the install. *The lead on f204-12.*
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
- The rule that writes a home folder as `~/…` exists in three places. The waiting ticket f438-01-home-path-written-once already merges two; this review added setup's to it.
- When `setup --again` refuses a broken agent of your own, its message says to correct it, but also to run `setup --again`. Not worth a run.

### 8. How the work went
- All three new tickets passed at the first attempt. The review fixed two small things: a second way of writing a setting's value, and the home folder offered as `~/.` when a project sits right in it.
- You found both gaps by using setup, not the reviews: the plan had capped it at three questions, and it chose the models and the folder without saying so. It now says each choice at the end.

### 9. What clogged the factory line
- On 24 December, the card's last two tickets of the first round waited about 7 hours behind a dashboard test that fails now and then. The suggestion above to run such tests once more is the fix.

<!-- runner report -->
<!-- /runner report -->
