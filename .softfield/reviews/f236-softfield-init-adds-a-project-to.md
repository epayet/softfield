# F236 review: softfield init adds a project only when its setup ends and doctor passes

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** review round 1 done. The review found seven gaps and fixed them all; ready for sign-off.

### In short
A project set up in a terminal joins the factory only through `softfield create`, on your yes, and one the runner can't start says why on its desk.
It matches the plan; there was no mock-up.

### 1. What changed
- `softfield init` no longer puts the project on the Projects page. `softfield create` does, once everything `softfield doctor` checks passes.
- In the setup session, Claude asks "Ready to add <name> to the factory?", runs `create` on your yes, then says you can leave.
- If you leave early, nothing is added and the terminal says how to finish. `softfield init` in the same folder carries on where you were.
- When the runner can't start a project, its Planning desk shows "Can't start" with the branch it's on or the files not committed. It clears by itself.

### 2. How to test it yourself
1. In a new empty folder, run `softfield init`. When Claude greets you, leave with `/exit`: the terminal says the project isn't in the factory yet, and the Projects page doesn't list it.
2. Run `softfield init` there again: Claude carries on with the setup. Finish it, say yes to ADR 00 and to adding the project, and check it is now on the Projects page.
3. With the runner stopped, leave a file uncommitted in coaster-ranker's folder, then start the runner: coaster-ranker's Planning desk says "Can't start" and names the file.
4. Remove the file. At the runner's next round the item is gone.

### 3. Done when, as of now
- **Met:** `init` adds no project; `create` runs `doctor`'s checks, adds the project last in your order, puts its card on the desk and asks the lead to plan it. When a check fails, nothing is added.
- **Met:** `doctor` only checks, and accepting ADR 00 no longer adds the project.
- **Met:** a project off its main branch, or with files not committed, gets one item saying so while the other projects go on. It goes when the project starts.
- **Your check:** Claude's question and its last words in a real session (step 2). The tests use a stand-in for Claude.
- **Your check:** the "Can't start" item on your phone (step 3). No project is stuck now, so the live pages have none to show and this rests on the tests.

### 5. Decisions made along the way
- **"Can't start" is a group of its own, first on the desk.** The plan only said an item on the desk; it comes first because nothing in that project runs until it is fixed. *The lead, on f236-03.*
- **The Overview counts it with the desk's items, and a browser notification opens the desk.** It has no line of its own, as for a blocked ticket. *The lead, on f236-03.*
- **A forgotten project comes back even when its folder has moved.** `create` refused it before, though `init` offered Continue for it. *The review.*
- **Continue no longer starts the setup from the idea.** Claude picks up from what `doctor` says, as for a setup left early. *The review.*
- **The Forget question now says to run `softfield create` in the folder.** It is one step where it was `init`, then Continue, then `create`. *The review.*

### 6. What next
- **Factory:**
  - From this review:
    > When a project's folder is gone or its project.toml doesn't load, say so on its Planning desk as "Can't start" does: today `_project_configs` in `runner/cli.py` skips a missing folder without a word and says a broken file once, in the runner's terminal only.
  - Older code in the files it touched:
    > Simpler: in runner/cli.py, make `_create` and `setup.join` in runner/setup.py share one function for adding a project (register it, publish its cards, ask for its first plan), about 6 lines less and one place to change.
  - A feature idea:
    > When a project can't start because of files not committed, let me see what changed in them from its desk and ask the lead to commit or undo them, so I can unblock it from my phone.

### 7. Left for later
- On no branch at all (a detached checkout), the item reads "it isn't on its main branch (HEAD)". It is rare and still true, so it stays.

### 8. How the work went
- Two sentences about setup were already wrong when they were written: F124's and F273's tickets, merged five days after `create`, still described the way before it. Both are corrected.
  > When a ticket waits while another card's work merges into the files it names, have its job read those merges first and correct the ticket's quoted words, so a page never describes the way before.
- The tests for bringing a project back used a folder that had never moved, while the `init` test beside them used one that had. The gap between the two hid the refusal.

<!-- runner report -->
<!-- /runner report -->
