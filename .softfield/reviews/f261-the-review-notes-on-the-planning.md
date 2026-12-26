# Review: F261, A short review on the card's thread, with the whole review one tap away

- **Status:** reviewed on 2026-12-26 (sign-off round 2, review round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
A card's thread now shows its review as two lines and four closed folds: What changed, How to test, Ideas, and Lessons and memory.
It matches the plan and the mock-up, except that the plate is now a bit over half a phone screen.

### This round
- **The checks were unclear, and you never look at them.** The "met / your check" count and its quotes are gone from the thread; they stay in the whole review. Only a part of the plan that isn't done still shows, as "Not done yet". Whatever only you can check is now a step of How to test, and no line may say "step 3 above" any more. To test: open F420's thread. Tickets: f261-03, f261-05, f261-06.
- **What changed, how to test and ideas are what you read.** What changed is back, as a closed fold above How to test. To test: tap it on F420's thread, it holds 4 points. Ticket: f261-03.
- **The memory suggestions were missing.** A new fold, Lessons and memory, shows them first with their usual buttons, then the lessons. Its count says "1 to keep or drop" while one waits for you. To test: open that fold on F420's thread, where the suggestion you kept says so. Ticket: f261-04.
- **Examples of checks only you could do that were worth it.** Nothing was built for this question. Three clear ones: on F256 you saw the top bar's words still sat at different heights; on F122 the first real project start showed a plate twice; F204's first install on another computer led to the ticket that explains Claude's folder question. Many others only said that something hadn't happened for real yet.

### 1. What changed
- A card's thread shows its review as In short, then closed folds with their counts: What changed, How to test, Ideas from this review, Lessons and memory. "Needs your answer" comes first, and only when something waits for you.
- Memory suggestions can be kept, edited or dropped from the thread. Each one, and each idea, is drawn there once.
- "Not done yet" is the only line left of the old checks. After a second round like this one it stays in sight, outside the closed "The whole card, as it is now".
- "The whole review ›" names only what the thread leaves out: Done when line by line, the decisions made along the way, what it cost. Matches the mock-up.

### 2. How to test it yourself
1. On your phone, open F420's thread in Planning: In short, then four closed folds, with no "met" or "your check".
2. Tap Lessons and memory: the suggestion you kept comes first, then three lessons. The two "runner report" lines under them are gone once this review's fixes are released.
3. The next time a review suggests a memory line, press its yellow button or Drop in that fold. It should turn "on its way" at once, and show as kept or dropped on the Memory page later.
4. Open F338's thread: "Not done yet" shows under In short, with one line.
5. On this card's own thread, check that "Not done yet" shows without opening "The whole card, as it is now".

### 3. Done when, as of now
- **Met:** F420's thread shows In short, then the closed folds What changed, How to test, Ideas from this review and Lessons and memory, with no "met" or "your check" (read on the live page).
- **Met:** a review with a part of its plan not done shows it as "Not done yet" (tests, with and without a second round).
- **Met:** a review with a decision waiting shows it open, above In short (tests).
- **Met:** an old review with no In short shows the first sentence of What changed (F216's thread does).
- **Your check:** keeping or dropping a real memory suggestion from a thread. The tests press Remember in a browser; no real suggestion waits today, since F420's is already kept.
- **Not yet:** the review in under half a phone screen. With the two folds added this round it takes about 500 px of an 800 px screen on F420's and F216's threads.

### 5. Decisions made along the way
- **"Not done yet" stays outside the closed fold after a second round.** The plan put it under In short, which a second round folds away, and signing off closes the card without it. *The review.*
- **The first sentence is read past a line's end.** The plan stopped it there, but many old reviews wrap their lines, and M65's stopped at "best places in green,". *The review, round 1.*
- **"None." written as a bullet counts as nothing waiting,** on the thread and the card's page. At least nine old reviews have it that way. *The review, round 1.*
- **In short also works above an old numbered-list sheet.** Otherwise that one heading would have hidden the rest of the sheet. *The lead, on f261-01.*
- **The half-screen limit gave way to the folds you asked for.** Dropping a fold, or making the rows lower than a thumb needs, would bring it back; I'd leave it. *The review.*

### 6. What next
- **Factory:** the first two are still open from the last review.
  > When a ticket folds or hides something on a page, have the plan list every test that clicks inside it, and say to open the fold first: F261's first two failed attempts broke 12 browser tests that press an idea's buttons, and `tests/factory_dashboard/test_thread.py` wasn't in the ticket (`runner/instructions/task-writing.md`).
  > Simpler: in `factory_dashboard/sheet.py`, `_caught` sorts the findings in SQL and again in Python, and `_outcome` has a "report" case its last line already covers; keep one of each, about 8 lines less.
  > On the desk, show each To sign off row's In short, and how many memory suggestions wait in it, so I can choose which card to sign off without opening each thread.

### 7. Left for later
- "ready to sign off" beside the plate's title, from the first mock-up: the Sign off button already says it.

### 8. How the work went
- Both rounds had the same gap: tests with tidy samples passed while real pages were wrong. This time 247 of 366 stored reviews ended with the runner's own marker lines, which showed as text; reading F420's live thread found it.
- The checkpoints caught a real slip early: the link still said "What changed" on old reviews. The small fix ticket passed at the first attempt.

### 9. What clogged the factory line
- 1 h 40 min of Qwen on f261-04: one failed attempt, and one you stopped. Sonnet then finished it in 9 minutes. The ticket changed two pages; bug-57, already ready, sends such a ticket to the lead.

<!-- runner report -->
<!-- /runner report -->
