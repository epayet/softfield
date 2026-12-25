# Review: F423, starred rows on the queue page take their full width

- **Status:** review round 1 done on 2026-12-25; one should-fix, in the test only, fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
A starred reply on the queue page now reads like any other row, with the ★ in front of its words.
It matches its plan; the card has no mock-up, as it restores the look the rows already had.

### 1. What changed
- The words of a starred row take the row's full width instead of a narrow column with about one word per line.
- In the test's example, a starred row at work goes from 605 px tall to 115 px on a phone and 74 px on a wide screen, the same as without the star.
- The ★ comes after "Working now" or "Runs next…" and before the project's name.

### 2. How to test it yourself
1. Star a planning thread and send it a message.
2. After the runner's next pick, open the Queue page on your phone while the reply still waits.
3. The row shows its number, then ★ and its words on normal lines.
4. When the reply runs, look at Working now at the top: the tag comes first, then the ★.

### 3. Done when, as of now
- **Met:** a starred row is as wide and as short as the same row without the star, on Working now, in the list and inside a fold (measured in a browser at 390 and 1200 px).
- **Your check:** a real starred reply on your phone. None was waiting during the review, so the live page had no ★ to look at.

### 8. How the work went
- One ticket, passed at its first attempt by Qwen in 16 minutes. The fix was right, but its test only read the page's code and left out Working now and the fold; the review replaced it with one that measures the drawn rows and fails on the old page.

<!-- runner report -->
<!-- /runner report -->
