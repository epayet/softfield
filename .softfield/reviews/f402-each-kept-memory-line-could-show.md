# Review: F402, A kept memory line links to the review, thread or report it came from

- **Status:** reviewed on 2026-12-24 (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
On the Memory page, "from F388's thread" and the like now open the review, thread or report they name.
It matches its plan, with one change to where "the general thread" leads. There was no mock-up.

### 1. What changed
- In each file's Remembered section, "from …" is a link for a review, a planning thread or a weekly report. Before, only reviews had one. It works in Formatted and in Raw.
- A suggestion waiting for you has the same link, wherever its plate shows: Memory, a card's review, a thread or a report.
- A link never guesses the project: when a line in your own files names a card that two projects have, the words stay plain.
- "Ask the lead" on a suggestion from a general thread now goes to that thread. It would have been sent to one that doesn't exist; no such suggestion exists yet.

### 2. How to test it yourself
1. Open Memory with softfield picked. In This project, open project.md and go to Remembered: "from F388's thread" opens F388's thread, and "from the backfill" is plain text.
2. Press Raw on the same file: the same words are links.
3. Under Your preferences, open engineering.md: "from F384's review" opens that card.
4. Pick travel-companion. In its project.md, "from M18's thread" opens that project's M18 thread.
5. Under Waiting for you, tap "from F121's review" on its plate: it opens F121's card.

### 3. Done when, as of now
- **Met:** a review, a thread, the general thread and a report each link in Formatted and Raw; the backfill, and a card nobody has, stay plain (tests).
- **Met:** a key two projects share links from each project's own file to that project, and from your own files to neither (tests).
- **Met:** a waiting suggestion from a thread links to the project its message was written in (tests).
- **Met:** one function makes every link, and the two old copies are gone.
- **Your check:** the links on the live page. The review could read the page's words but not its link addresses, and its reading stopped before This project.

### 5. Decisions made along the way
- **"From the general thread" in a project's own file opens that project's general thread.** The plan sent it to Softfield's, which would be a guess: every project has a general thread. In your own files it still opens Softfield's. *The review.*

### 6. What next
- **Factory:**
  > Let `softfield look page` show one part of a page and print each link's address, since F402's review couldn't check its own links on the live Memory page: the text stops at 40,000 characters, before This project, and links show as plain words.
  > In `factory_dashboard/templates/_partials/memory_line.html` and `source_link` in `factory_dashboard/card.py`, make the "Asked the lead" link and the report link carry the project: without it, a question asked on a travel-companion thread links to Softfield's, and a report opened from another project's Memory page switches the picker to softfield.
  > Simpler: in `factory_dashboard/memory.py`, `text_html` and `formatted_html` find the Remembered section with the same three lines; make it one helper both call, about 4 lines less.
  > Simpler: in `tests/factory_dashboard/test_memory.py`, `test_waiting_for_you_shows_each_source_and_not_what_was_kept_or_dropped` keeps its author's debugging branch and finds each plate by a pattern `_plates` already has; use `_plates`, about 15 lines less.
  > On a suggestion's plate that says "kept", link to the line it became on the Memory page, so I can go from a review to the rule as well as from the rule to its review.

### 8. How the work went
- Sonnet built it in one attempt, in under 4 minutes. The plan had already found the general thread's wrong name, but the same pattern was written twice more in the code and one copy kept the fault. There is now one pattern.

### 9. What clogged the factory line
- The ticket waited about 5 days between your approval (19 Dec) and its start (24 Dec). About 2 of those were Claude's weekly limit, which last week's report already has an idea for; then it had its turn, last on the board.

<!-- runner report -->
<!-- /runner report -->
