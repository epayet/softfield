# Review: F338, developer attempts read big files in parts and stop when they lose what they read

- **Status:** done, signed off by the owner on 2026-12-03.

**Status:** reviewed, round 1: no blocking or should-fix findings; ready for sign-off.

### 1. What changed
- A developer's prompt now lists each file over 400 lines that its ticket names, with its length and the line where each name in the ticket's Context is defined, and tells it to Grep, then read 200 lines at a time. Developer note 11 says the same for files the ticket doesn't name.
- An attempt whose prompt shrinks below 80% of its largest before its first edit is stopped right then, "stopped: lost what it read", minutes in instead of at minute 20. The retry is told which long files it read whole, with their lengths, and how to read them this time.
- The no-edit stop is plain again at minute 20: the wait until minute 35 for the step in hand is gone.

### 2. How to test it yourself
1. On the dashboard, open the next local developer job whose ticket names a long file (a `test_milestones.py` or `dashboard.css` ticket) and check that its prompt has the list of long files, just before the "Finish by running" line.
2. Watch the Agents or Jobs page over the next few days for a job ending "stopped: lost what it read": it should end a few minutes in, not at minute 20.
3. Open that ticket's next attempt: its prompt names the files read whole, with their lengths, and says to Grep, then read with offset and limit.
4. Check that no attempt runs past minute 20 with no edit.

### 3. Done when, as of now
- **Met:** a ticket naming a file over 400 lines gets the file's length, the line of each name its Context backticks, and the rule to read in parts (`test_the_prompt_maps_the_long_files_and_the_names_context_backticks`).
- **Met:** an attempt whose prompt shrinks before its first edit stops at that step with "stopped: lost what it read", and its retry names the files read whole. The tests replay f327-01's, f194-01's and f199-05's real prompt sizes. The live database has no such stop yet, since the code merged minutes ago.
- **Met:** an attempt with no edit at minute 20 is stopped then.
- **Not yet:** no-edit stops under 10% of local attempts (23% today). The weekly report will show it: the new stop is a job note of its own, beside "stopped: no edit after 20 min".

### 5. Decisions made along the way
- **A step's prompt is counted with its cached part, not its `input` alone.** A provider that caches reports a small `input` for a full prompt (f1-18's probe), which would look like lost reading. The card's D2 named `input`. *Lead, f338-02.*
- **A file read whole has its length counted from the file, not from what the read said.** A capped read reports only where it stopped (`dashboard.css` would show as 692 lines, not 1,904). Files outside the repo keep the length the read reported. *Lead, f338-02.*

### 6. What next
- **Factory:**
  > On a developer job's page, draw each step's prompt size as a small row of bars against the window, so I can see where an attempt's room filled and was cut.

### 8. How the work went
- Three lead tickets, each merged on its first attempt, about $1.47 in all. The card's step-by-step reading of f327-01's stream gave the tests their real numbers, so the stop's threshold is tested on the attempts that caused the card.

<!-- runner report -->
<!-- runner report -->
