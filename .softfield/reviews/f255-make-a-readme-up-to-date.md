# Review: F255 A README that welcomes people who want to use or work on Softfield

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- The README now speaks to someone who has never heard of Softfield: how it works in five lines, what to install, how to install it, and a first project, before your daily table.
- It is honest about where Softfield stands: one person's factory, used daily on Linux, never installed on another computer, with a list of known gaps.
- Your daily table gains the lead session, pause and resume, phone notifications and sign-off. A new part, "Make it yours", says how to replace your opinions and settings with one's own.
- A command that is renamed or removed, or a file that moves, now fails the tests until the README is corrected.

### 2. How to test it yourself
1. Open the README on GitHub, on your phone, and read down to "Your first project" as if you had never seen Softfield.
2. Read "Known gaps" and "Make it yours": check you are happy to say this in public.
3. Tap a few links, such as the notifications steps and the licence.

### 3. Done when, as of now
- **Met:** the README follows the planned order, with the status, the needs, the install from GitHub and a first project before the daily table. F332 has since rewritten its opening lines.
- **Met:** the daily table covers `softfield lead`, pause and resume, and `notify setup`; paths read as defaults, and "Make it yours" names `~/.config/softfield/owner.md`.
- **Met:** "Working on Softfield" points at `AGENTS.md`, the full check and the worktree tip, and the README ends with the MIT licence.
- **Met:** the rules in `AGENTS.md` are numbered 1 to 8, with the same text.
- **Met:** a test checks every command the README names and that the everyday ones are there. The runner and dashboard tests pass (5,420).
- **Your check:** that it reads as welcoming. Nobody has followed it on a clean computer yet; that is F204's work.

### 5. Decisions made along the way
- **People who work on Softfield are told to install it and run its setup once.** The README said they didn't need the factory, but on a fresh computer the checks stop without those settings and the commit hook calls the installed command. The other option, checks that need no setup, is suggested below. *The review.*
- **The README warns that the dashboard has no password.** With `--lan`, anyone on the same network can open it and approve plans; the plan didn't ask for the warning. *The lead on f255-01.*
- **Two mentions of an `AGENTS.md` rule by its number were corrected too.** They were outside the ticket's files, and the new numbering would have made them wrong. *The lead on f255-01.*

### 6. What next
- **Factory:**
  > Let `softfield check-all` run on a fresh clone with no `softfield setup`: in runner/cli.py it loads the whole machine's settings only to read the project's own time limit, so someone who just wants to fix a bug in Softfield is stopped at the first check.
  > Make the README's command test check the options and second words too (`run --here`, `service install --local`, `notify setup`), since tests/runner/test_cli.py only checks the first word after `softfield`.

### 7. Left for later
- F204's ticket f204-08 rewrites the needs, install and update parts once the install is proven on a clean computer.

### 8. How the work went
- One ticket, passed at the first attempt in 3 minutes for $0.83. The plan had already checked the old README against the code and listed what was missing.
- The only wrong step was one your computer can't show, because everything is installed here. F204's clean-computer proof should also follow the "Working on Softfield" steps.

<!-- runner report -->
<!-- /runner report -->
