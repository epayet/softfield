# Review: F274, Pre-flight refuses a commands: prefix that can only match itself

- **Status:** review round 1 done on 2026-12-25; one nit, nothing to fix; ready for your sign-off.

## Sign-off sheet

### In short
A lead ticket that asks for a command ending in an address or a cut-off word is now refused before it runs, with what to write instead.
It matches the plan; the card has no mock-up.

### 1. What changed
- A `commands:` entry whose last word holds `://`, or ends in `/`, `=` or `?`, is refused. The message names the entry and says where to end it: `curl -s`, not `curl -s https://danbooru.donmai.us/`.
- The refusal shows wherever a ticket's other problems do, so a planner job sees it before you approve its tickets.
- The ticket instructions say so in one line, beside `commands:`.
- F231's waiting ticket had the same fault, which would have refused all 48 of its removals. It now asks for `rm`.

### 2. How to test it yourself
1. Let F231 run: its ticket is the first real one this change repaired.
2. Open the board: the set-aside bugs F231 lists have left the Seed column, and its ticket is merged, not blocked.

### 3. Done when, as of now
- **Met:** an entry ending in an address, `/`, `=` or `?` is refused, in the plan's words (six cases tested, with the one that blocked waifu-gallery's ticket).
- **Met:** an entry with a `?` gets this message, not the general one.
- **Met:** plain entries such as `ollama list` and `rm docs/old.md` still pass, and git and your own commands are still refused.
- **Met:** the line is in the ticket instructions, and F231's entry is corrected with nothing else in that ticket changed.
- **Met:** the four ready tickets that name commands pass the ticket check.
- **Your check:** F231 removing its files, which only its run can show.

### 7. Left for later
- An entry that is only an address, with no command before it, is refused too, but "end the entry before it" then makes no sense. No ticket has had one, so it isn't worth a run.

### 8. How the work went
- Sonnet built it at the first attempt, in 5 minutes for $0.26. The plan had already found F231's ticket with the same fault, so the new rule didn't stop a waiting ticket.

<!-- runner report -->
<!-- /runner report -->
