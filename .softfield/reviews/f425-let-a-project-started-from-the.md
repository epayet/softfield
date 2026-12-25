# Review: F425, A project started from the Projects page can be in JavaScript

- **Status:** review round 1 done on 2026-12-25; one finding, fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
A project you start from the Projects page can now be in JavaScript, whether you ask for it or the lead recommends it.
It matches the plan and ADR 65, but no JavaScript project has been started yet, so your test below is the first real one.

### 1. What changed
- The job that sets a new project up may now run JavaScript's own tools (`npm` and `npx`), so it can install a JavaScript skeleton and prove its checks pass.
- A package can't run its own code on your computer just by being installed: the setup is told to turn that off first. A package that needs it is named in ADR 00 for you.
- For any other language (Go, Rust…), the lead says it has to be set up in a terminal, and offers the nearest choice the page can do.
- Docker is still never run by a job, and the page itself looks the same.

### 2. How to test it yourself
1. On the Projects page, start a small project with "Built with: JavaScript, Vite", as an app opened in a browser.
2. Wait for the lead's reply on its first card: it should bring ADR 00, with JavaScript as the stack and its checks passing.
3. Approve ADR 00: the project joins the factory.
4. Press Run, then open the app: a plain "<name> is set up" page.

### 3. Done when, as of now
- **Your check:** a project "Built with: JavaScript, Vite" comes back with ADR 00 and a skeleton whose checks pass. The job is allowed the tools and told how (tests), and Node 24 is on the runner's path.
- **Your check:** approving ADR 00 adds it to the factory, and Run opens its page. This card changed nothing in either step.

### 5. Decisions made along the way
- **The "no code at install" setting goes in every folder that has its own packages, and in the app's Docker image; nothing is installed for the whole computer.** npm ignores a setting left in a parent folder, so a project with its frontend in a subfolder would have had no protection. *The review.*

### 6. What next
- **Factory:**
  - From this review:
    > The review's prompt gives the test command without the project's `test_workers`, so on Softfield it runs in one process and passes 10 minutes, where 16 workers take under 2: let `check_line` in `runner/prompts.py` add them when it names the whole suite, as the gates do.
  - Older code in the files it touched:
    > Simpler: in `runner/planner_job.py`, `run_planner` and `run_setup` end with the same steps (keep the session, store the lead's reply, put the item on my desk, notify); one helper for both saves about 15 lines.
  - A feature idea:
    > Once a first JavaScript project has been set up from the Projects page and has merged a few tickets, turn the guide it wrote into Softfield's own JavaScript guide, beside the Python one, so the next project starts from it.

### 7. Left for later
- The runner's path names one exact Node version (24.18.0). If you remove that version when you update Node, the lead will say npm is missing though your terminal has it.

### 8. How the work went
- One ticket, passed at its first attempt by Sonnet in under 3 minutes for $0.27: the plan had already settled every choice.
- The ticket checked npm's page on what the setting does, not the page on where npm looks for it, and the guide had the same gap.
  > Remember (engineering): When a safety rule rests on a tool's settings file, check in the tool's own docs where it reads that file from and when it ignores it, because a setting in the wrong place protects nothing and says nothing.

<!-- runner report -->
<!-- /runner report -->
