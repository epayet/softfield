# Review: F459, Tap an answer on a question the lead asks in a conversation

- **Status:** reviewed on 2026-12-28, round 1; four should-fix, all fixed by the review. Ready for your sign-off.

## Sign-off sheet

### In short
When the lead asks you to pick between options in a conversation, you tap one and press Send.
It is built to its plan and mock-up, but no real reply has options yet, so the first one is yours to check.

### 1. What changed
- A question between options shows them as buttons, with "Lead's pick" on the lead's. Nothing is pressed until you tap, and a second tap takes your answer back.
- Comment… stays under them, to add to your answer or give another. The line above the reply box counts "1 of 1 answered".
- An older reply, or one you have just answered, keeps its options in view, switched off. If the lead writes options wrongly, you lose only the buttons, not the reply's other points.
- The page's parts and styles match the mock-up. The pictures can't show it: F459's own conversation has no question with options, so they show the page as it was.

### 2. How to test it yourself
1. On your phone, ask the lead something with two possible answers on any card, and wait for the reply. Its question shows buttons, none pressed, one marked "Lead's pick", and the text above doesn't list the options again.
2. Tap one: the line above the reply box says "1 of 1 answered". Tap it again: "0 of 1".
3. Tap one, add a few words under Comment…, and press Send. Your message shows "On N: Chose: …" with your words on the next line.
4. Read the lead's next reply: it follows what you chose.

### 3. Done when, as of now
- **Met:** a question's options are buttons with the lead's pick marked and none pressed. One tap answers, a second takes it back (browser tests).
- **Met:** Send posts "Chose: …" with your added words on the next line, and words alone go as a plain comment. Edit on the sent message keeps the answer (browser tests).
- **Met:** an answer not sent yet comes back after a reload, and when the conversation is redrawn (browser tests).
- **Met:** the options are switched off on an older reply and while a reply is on its way. On a phone they are at least 44 px tall and the layout check passes (browser tests).
- **Met:** a question with no list of answers looks and works as before.
- **Your check:** the lead really gives options on its next question, and follows the one you tapped. None of its 1,505 stored replies has any, as it was only just told to.

### 5. Decisions made along the way
- **An answer in your own words counts as "answered", not as a comment.** It follows the mock-up; the card didn't say it. *The lead, on f459-03.*
- **Options the lead puts on a point that isn't a question are dropped, and only the session report says so.** That point asks you nothing, so its text stays as written. *The plan, in f459-01.*

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: `run_planner` and `run_setup` in `runner/planner_job.py` each report what a lead's reply couldn't use, keep its session and store its message with their own copy of the same lines, and F459 changed only one of them; make it one function both call, about 12 lines less.
  - A feature idea:
    > On an older reply in a conversation, mark the option I tapped on each question, so I can see what I chose without looking for my message.

### 8. How the work went
- Moving the buttons to a shared file was meant to change nothing on the plan page, but a settled plan then showed an option you had tapped and never sent as if you had chosen it. The review fixed it and added a test.
- The reason a reply's options or memory line couldn't be used was reported for a card's reply, but not for a new project's setup. Both report it now.

### 9. What clogged the factory line
- 1 h 05 min of Qwen on f459-02's first attempt, which failed 4 browser tests; the second passed in 30 minutes. One failed because the plan page ties its count to each comment box as it loads, which the ticket didn't say. The page no longer does that.

<!-- runner report -->
<!-- /runner report -->
