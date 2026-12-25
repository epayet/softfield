# Review: F402, A kept memory line links to the review, thread or report it came from

- **Status:** reviewed on 2026-12-25 (sign-off round 2), waiting for the owner's sign-off.

## Sign-off sheet

### In short
On the Memory page, "from F424's thread" and the like open the review, thread or report they name; on the review, thread or report itself, a suggestion's words are plain.
It matches its plan, with one change to where "the general thread" leads. There was no mock-up.

### This round
- **"If I'm on the review itself there is no need to link to where I am":** a suggestion's "from …" is now plain words on a card's review, a planning thread and a weekly report. It stays a link on the Memory page.
  To test: open Memory and tap "from F420's review" under Waiting for you. On F420's page, the same suggestion says "from F420's review" with no link.
  Ticket: `f402-02-plate-links-on-memory-only`.

### 1. What changed
- On the Memory page, in each file's Remembered section, "from …" is a link for a review, a planning thread or a weekly report. Before, only reviews had one. It works in Formatted and in Raw.
- A suggestion waiting for you has the same link on the Memory page only. Everywhere else its "from …" is plain words.
- A link never guesses the project: when a line in your own files names a card that two projects have, the words stay plain.
- "Ask the lead" on a suggestion from a general thread now goes to that thread. It would have been sent to one that doesn't exist.

### 2. How to test it yourself
1. Open Memory with softfield picked. Under Waiting for you, tap "from F420's review": it opens F420's card, where the same words are not a link.
2. Back on Memory, in This project, open project.md and go to Remembered: "from F424's thread" opens F424's thread, and "from the backfill" is plain text.
3. Press Raw on the same file: "from F424's thread" is a link there too.
4. Under Your preferences, open engineering.md: "from F384's review" opens that card.
5. Pick travel-companion. In its project.md, "from M18's thread" opens that project's M18 thread.

### 3. Done when, as of now
- **Met:** on the Memory page, a review, a thread, the general thread and a report each link in Formatted and Raw; the backfill, and a card nobody has, stay plain (tests).
- **Met:** a suggestion's "from …" has no link on a review, a thread or a report, and still has one on the Memory page (a test for each).
- **Met:** a key two projects share links from each project's own file to that project, and from your own files to neither (tests).
- **Met:** a waiting suggestion from a thread links to the project its message was written in (tests).
- **Your check:** the links on the live pages. The review can read a page's words there, but not which of them are links.

### 5. Decisions made along the way
- **"From the general thread" in a project's own file opens that project's general thread.** The plan sent it to Softfield's, which would be a guess: every project has a general thread. In your own files it still opens Softfield's. *The review.*

### 6. What next
- **Factory:**
  > Let `softfield look page` show one part of a page and print each link's address, since F402's reviews couldn't check its links on the live Memory page: the text stops at 40,000 characters, before This project, and links show as plain words.
  > In `factory_dashboard/templates/_partials/memory_line.html` and `source_link` in `factory_dashboard/card.py`, make the "Asked the lead" link and the report link carry the project, and drop the "Asked the lead" link on the thread it opens: today a question asked on a travel-companion thread links to Softfield's, and a report opened from another project's Memory page switches the picker to softfield.
  > Simpler: in `factory_dashboard/memory.py`, `text_html` and `formatted_html` find the Remembered section with the same three lines; make it one helper both call, about 4 lines less.
  > Simpler: in `tests/factory_dashboard/test_memory.py`, `test_waiting_for_you_shows_each_source_and_not_what_was_kept_or_dropped` keeps its author's debugging branch and finds each plate by a pattern `_plates` already has; use `_plates`, about 15 lines less.
  > On a suggestion's plate that says "kept", link to the line it became on the Memory page, so I can go from a review to the rule as well as from the rule to its review.

### 8. How the work went
- The first plan put the link on every plate without asking what it would open from each page. You saw it at sign-off; the fix was one switch, which Qwen built in one attempt of 18 minutes.
- In the first round, one pattern was written three times in the code and one copy kept a fault. There is now one pattern.

### 9. What clogged the factory line
- The first ticket waited about 5 days between your approval (19 Dec) and its start (24 Dec). About 2 of those were Claude's weekly limit, which the report of 14 Dec already has an idea for; then it had its turn, last on the board.

<!-- runner report -->
<!-- /runner report -->
