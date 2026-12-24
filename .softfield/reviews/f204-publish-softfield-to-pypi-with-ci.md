# Review: F204 A friend can install Softfield and use it on any project

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- Two commands install and configure Softfield on a new computer: `uv tool install git+https://github.com/epayet/softfield`, then `softfield setup`, which checks what is installed and asks three questions.
- It works with Claude alone, or with any model LM Studio serves. With Claude alone, a ticket stopped by a usage limit or an expired login waits, and loses no attempt.
- A project can carry its own language guide, and an installed copy now has the workflow page its instructions cite.
- The README takes a friend from the link to a first project, then updating and uninstalling. `softfield service install --local` keeps the dashboard on one computer, and `softfield --version` names the commit.

### 2. How to test it yourself
1. Once you've signed off and GitHub has the new main, send your friend the repo's link and nothing else.
2. They follow "What you need" and "Install" on their Linux or WSL2 computer. Note every place they stop or ask you something.
3. In a project of theirs, they run `softfield init` and finish the setup with Claude, then `softfield doctor` and `softfield create`.
4. They run `softfield run` and `softfield dashboard`, and wait for their first card's plan.
5. On your own computer, run `softfield setup`: it should list what is installed, say your settings load, and change nothing.

### 3. Done when, as of now
- **Met:** an installed copy has `docs/workflow.md`: the package built from this code contains it.
- **Met:** a machine with Claude and no local model runs developer tickets, and waits at a usage limit without losing an attempt. This is shown by tests with a stand-in for Claude, not by a real limit.
- **Your check:** the friend installs it from the README alone, sets up one project, and its first card is planned. Nobody has installed it on another computer yet, and WSL2 has never been tried.

### 5. Decisions made along the way
- **An expired Claude login holds a ticket as a usage limit does.** Without a local model, it used up a ticket's attempts in seconds and sent it to an escalation. Now you are asked to log in and the ticket goes on. *The review.*
- **With Claude alone, developer tickets also stop at the share of Claude you keep for yourself.** The fast lane, Run this now and the two switches still go past it. The plan only spoke of the real limit; the ticket asked for this. *The lead on f204-02.*
- **`init`, `doctor` and `run` refuse to start before `softfield setup`.** They used to stop on a missing setting's name. *The lead on f204-03.*
- **No install script and no check on GitHub.** You dropped both on 24 December, so a change that breaks installing shows only when someone installs or updates. *You, in the second replan.*

### 6. What next
- **Factory:**
  > When only Claude develops and the connection drops, make a developer ticket wait and try again a few times, as lead jobs do, instead of losing an attempt each time (`_develop` in runner/developer_job.py).
  > When someone picks their own opinions in `softfield setup`, write a short neutral engineering.md beside owner.md, because today my own taste in code still goes to all their jobs until they write one.
  > When check-all fails a lead ticket only on tests its changes can't reach, run those tests once more before blocking it, and say in the report that they fail now and then.
  > Simpler: in runner/templates/opencode.json, remove my own Ollama models, since each computer's settings now add the models they name, and let those settings say when a model reasons; it saves about 36 lines.
  > Add a `softfield report-problem` command that prints the version, what `softfield setup` finds and the last error, with names and paths removed, so my friend can paste it to me when something breaks.

### 7. Left for later
- PyPI, numbered versions, a Mac, and the full tests on GitHub: worth it once more than one friend uses it (the card's "Later").

### 8. How the work went
- Eight of the nine tickets passed at the first attempt. The ninth was blocked by a dashboard test that fails now and then and had nothing to do with it. Four such tests now wait for the server's answer.
- The plan covered Claude's usage limit but not the other ways Claude can stop. The login is fixed here, and the lost connection is suggested above.

### 9. What clogged the factory line
- The last two tickets waited about 7 hours, from 04:01 to 11:16 UTC, behind that failing test, its two replans and their approval. Other cards ran meanwhile. The suggestion above to run such tests once more is the fix.

<!-- runner report -->
<!-- /runner report -->
