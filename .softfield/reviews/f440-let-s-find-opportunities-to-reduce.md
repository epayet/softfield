# Review: F440, Say it once on every page, and give the plain table pages the factory look

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
Every page you listed says a thing once, with short times and nothing about nothing, and the table pages open with the page plate.
It matches the plan and the mock-up, after the review repaired a project's page, where nearly every card link was dead.

### 1. What changed
- Jobs, Runs, Agents, Tickets, Milestones and a project open with a plate and real counts, as do Queue and History. Times read "26 Dec 10:36", and hidden rows are counted, with a link that shows them.
- Planning, the Board, the Overview, Memory and a proposal's review lost their repeated lines and how-to sentences. The Board's explanations are in one fold at its foot, and Planning lists the 20 latest archived conversations.
- Agents has a machine plate for each agent at work, and its numbers per merge count developer tickets only. A job shows its checks as a line of stations. Bench opens from the foot of Agents.
- Matches the mock-up, except that a project's Runs say how each run went instead of "ended", and Jobs has a Project column when you have several projects.

### 2. How to test it yourself
The review's own fixes show once this version is live.
1. On your phone, open Projects, then softfield: the newest cards come first (F482, F481…). Tap one: its page opens. The run going on now, if any, is the first under Runs.
2. Open Agents: only the agents that really worked this month have a plate; those you only tried in replays are in the fold under the table.
3. Open Jobs and tap a job with checks: the stations wrap and no name runs into the next one.
4. Open Tickets and tap a card's name in the Card column: the list shows that card's tickets. "Set aside" is a closed fold at the very bottom.
5. Look at Planning, the Board and the Overview for a minute: say if a line you needed is gone.

### 3. Done when, as of now
- **Met:** every time on Jobs, a job, Runs, a run and a project reads like "26 Dec 10:36", in local time.
- **Met:** Jobs leaves out the "is Claude back" checks (546 today) and Runs the runs that did nothing, each with one link that counts and shows them.
- **Met:** a run's page is the run of the project it was opened from, also when two projects' runs share a name (tests).
- **Met:** Agents prints no "None", and Claude's numbers per merge count only its developer tickets.
- **Met:** the repeated lines are gone from To sign off, the seeds and the ripe cards.
- **Met:** Planning lists the 20 latest archived conversations and links to all 421.
- **Met:** a proposal's review has no how-to-read sentence and no colour key, and Memory never says "This file is yours".
- **Met:** under the pace, neither the Overview nor Planning writes today's pace; the dashed post on the bar still marks it.
- **Met:** a card on the Board with no ticket done keeps its empty bar and "0 of 2 tickets".
- **Met:** Milestones and a project's page name a card by its short key, and both link to the right card (a project's page did not until this review).
- **Met:** Tickets opens on the tickets, with those set aside folded under them.
- **Met:** the eight pages use the same page plate; nothing new blinks, and no new ornament uses a status or agent colour.
- **Your check:** on your phone, open a project, Agents, a job and Tickets, and see that each reads cleanly and its links open the right thing.

### 5. Decisions made along the way
- **An agent that only replayed old tickets isn't "at work".** The week's benches gave 15 trial agents a plate that said only "replays, $0"; they are now in the fold. *The review.*
- **A project's Runs list only runs with work, newest first, with how each went.** Every row said "ended", and a run still going never showed. A link opens all runs. *The review.*
- **A project's ten latest cards are the last ten planted.** The start time it sorted by is empty on nearly every card, so F97, F6 and F1 came first. *The review.*
- **Harvested cards on the Board keep showing their code lines, with no progress bar.** A checkpoint asked for the bar, and the next one saw they never had it. *The lead, on f440-36.*

### 6. What next
- **Factory:**
  - Older code in a file this card touched:
    > Simpler: `factory_dashboard/jobs.py` and `factory_dashboard/runs.py` each work out a job's or a run's minutes from its start and end twice, with the same four lines; make it one function in `factory_dashboard/queries.py`, about 12 lines less.
  - The dead links passed every test because the sample cards are called "f1", which is already short. F481 had the same fault:
    > The dashboard tests' sample cards should look like my real ones: a long key like "f314-if-copilot-has-pacing-logic-it" and no start time, in `tests/factory_dashboard/conftest.py`, so a link or an order that only works on "f1" fails its test.
  - None of this card's 28 "before" pictures could be taken, because the version from before the card refuses a setting I added to my settings file since:
    > Before pictures should still work when my settings file is newer than the card's first version: give the old version a copy of my settings without what it doesn't know, and say so under the pictures.
  - Two ideas that follow from this card:
    > Runs draws all 1,457 runs and Tickets about 1,500 tickets on one page: show the 200 latest, like Jobs, with a link to the rest, and make "set aside" on the Tickets plate open its fold.
    > On Planning, a starred card says "Starred" three times: in the group's heading, on its row and on its star button. Keep the heading and the button.

### 7. Left for later
- The set-aside ticket bug-33 (the Tickets page's filters keep the project) is done by this review's fix: it can be dropped.

### 8. How the work went
- The project's page took four tickets and three checkpoints, and its card links were still dead, its order wrong and its running run missing. Its tests were green on tidy sample cards; the real page shows all three at a glance.
- Checkpoints kept the local model's tests honest, at a price: 23 of the 41 tickets were fixes, most of them on tests alone. The record of what the local model can do now says to name what a field really holds.

### 9. What clogged the factory line
- About 10 hours of the local model went to fix tickets, nearly 4 of them in attempts that failed. Realistic sample cards (the quoted idea above) would have caught some of it at the first ticket.

<!-- runner report -->
<!-- /runner report -->
