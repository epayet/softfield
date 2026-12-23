# Review: F412, The menu in your order: Queue, History, Projects, Memory, Reports first

- **Status:** reviewed in round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- After Overview, Planning and Board, the menu now reads Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench, Tickets.
- A computer's row and More on a phone share that order. On a narrower window, pages move into More from the end of the list, so Queue and History stay in the row longest.
- Matches the mock-up. The phone pictures show More closed; its list was read on the live page and is in the same order.

### 2. How to test it yourself
1. On a computer with the window at full width, read the row after the striped seam: the ten pages in your order, and no More.
2. Narrow the window slowly: Tickets and Bench leave first, then Agents and so on, each into More, with nothing cut.
3. With only some pages in the row, open one that is in More: More turns yellow and shows its name.
4. On your phone, tap More: the same ten in the same order.

### 3. Done when, as of now
- **Met:** f412-01 is merged, and the row and More list the ten pages in your order (tests, and the live page).
- **Met:** nothing in the bar is cut at any width where a page joins the row, or 1 px below it (browser tests).
- **Your check:** the order on your own computer and phone.

### 6. What next
- **Factory:** the local model's second try after running out of time rarely pays. In the last two weeks it passed 4 times out of 20, and the 16 others took about 10 hours.
  > When a developer's first attempt runs out of time, skip the second local attempt and give the ticket straight to the last attempt's agent, with the branch and the checks' output.
  > Tell the milestone review to run the tests in parallel, as the runner's own checks do: the review's instructions give the plain pytest command, which took 9 minutes on F412 where the parallel one took under 2.
  > Simpler: in `tests/factory_dashboard/test_app.py`, the menu's ten pages are written out four times (`TABS`, `TEN` and two tests' lists); keep one list of paths and names and build the others from it, about 25 lines less.
  > Let me drag the menu's pages into the order I want from the dashboard, with one send, and have the row and More both follow it.

### 8. How the work went
- The local model's first attempt was nearly right: one page joined the row too early, so the bar was a few pixels too wide. Its second attempt made no edit in 20 minutes, and Sonnet finished the ticket in 4 minutes for $0.19.
- The developer loosened one test to get it through the new order, in a file the ticket didn't list. The review made it exact again.

### 9. What clogged the factory line
- About 1 h 35 on f412-01's two failed local attempts: 75 minutes to the time limit, then 20 with no edit. The first suggestion under "What next" would save the second.

<!-- runner report -->
<!-- /runner report -->
