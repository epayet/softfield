# Review: F436, A memory suggestion shows the whole line it replaces, and what changes

- **Status:** review round 1 done on 2026-12-25; four findings, three fixed by the review and one small older one left for you to plant; ready for your sign-off.

## Sign-off sheet

### In short
A suggestion to change a memory line shows the whole line now and the line it would become, with the differing words marked.
It matches the plan and the mock-up.

### 1. What changed
- A Change shows two boxes, "Now" and "Would become": words that go are struck, new words are on violet. They stack on a phone and sit side by side on a computer.
- Its button says "Use the new line", or "Use my words" while Edit is open. A Forget strikes the whole line that goes.
- When the old line is no longer in the file, the suggestion says "Can't be done:" and why, with no button that would fail.
- A suggestion that leaves out the line's bold is now found, so F420's can be kept. Matches the mock-up.

### 2. How to test it yourself
1. On your phone, open Memory. F420's suggestion shows Now above Would become, with only the words about when requests reach the runner marked.
2. Press Edit: Would become gives way to a box, Now stays, and the button reads "Use my words". Press Cancel.
3. Open the same page on a computer: the two boxes are side by side.
4. If you agree with the new line, press "Use the new line". After the runner's next pick, reload: it has left the list, and This project's project.md has the new words.

### 3. Done when, as of now
- **Met:** a waiting Change shows the whole line now and the new one, only the differing words marked. Seen on the Memory page with F420's; the review, the thread and the weekly report draw it with the same code.
- **Met:** a waiting Forget strikes the whole line. None is waiting today, so this rests on the tests.
- **Met:** the button reads "Use the new line", and "Use my words" while Edit is open (browser tests).
- **Met:** a line that can't be found says so before a press. No real one is in that state, so this rests on the tests.
- **Met:** F420's suggestion, refused before, is found.
- **Your check:** whether the two boxes make it easy to judge a suggestion, on your phone.

### 5. Decisions made along the way
- **A bullet at the start of a suggestion isn't shown as a new word.** Two real suggestions in the report of 14 December had one, and the runner drops it when it writes the line. *The review.*
- **The Memory page's intro says "press a suggestion's yellow button".** It said "verb", which a Change's button no longer is. *The review.*

### 6. What next
- **Factory:**
  - A small fix:
    > When I press Ask the lead on a Forget suggestion, the message quotes no words, because factory_dashboard/static/idea.js reads them from the new line, which a Forget doesn't have; quote the line that would go.
  - A feature idea:
    > When I edit a memory file on the Memory page, show me the lines I changed as Now and Would become before I save, the way a Change suggestion does.

### 7. Left for later
- A Change that only adds or removes bold or code marks shows two identical lines, because both are compared as plain words, as planned.

### 8. How the work went
- The tests' suggestions were tidier than real ones: none began with a bullet. Comparing them with the stored suggestions showed the fault, and a test now has that case.

### 9. What clogged the factory line
- The local model spent 72 minutes on the comparison ticket and failed the lint check; Sonnet then finished it in 5. It got the ticket because Claude was at its limit until 12:50.

<!-- runner report -->
<!-- /runner report -->
