# Review: F261, A short review on the card's thread, with the whole review one tap away

- **Status:** reviewed on 2026-12-24 (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
A card's thread now shows its review as one short plate, with the rest folded or one tap away on the card's page.
It matches its plan and its mock-up, but for a small "ready to sign off" label.

### 1. What changed
- A thread's review now opens on two lines, In short, then a count such as "6 met · 1 your check", with only the lines that need you written out.
- How to test and Ideas from this review are closed folds with their counts. "Needs your answer" comes first, open, and only when something waits for you.
- What changed and Decisions made along the way have left the thread. "The whole review ›" opens them and says what's there. Every review from this one on writes its own In short.
- Matches the mock-up, except that "ready to sign off" beside the plate's title isn't there. The pictures show two finished cards, so they have no Sign off button; M65's live thread has it in its place.

### 2. How to test it yourself
1. On your phone, open F251's thread in Planning. The review takes under half a screen: In short, How to test with "5 steps", and The whole review.
2. Open F216's thread. It counts "6 met" and "1 your check", and writes out only the check. Tap How to test and Ideas from this review to open them.
3. Tap "The whole review ›": the card's page still has every section.
4. Open F210's thread: there is no "Needs your answer", because its review has nothing waiting for you.
5. In travel-companion, open M65's thread, which waits for your sign-off. In short is a whole sentence, and Sign off sits just above The whole review.

### 3. Done when, as of now
- **Met:** on a phone, F251's thread shows its review in under half a screen with the folds closed: about 285 px of an 800 px screen in the picture.
- **Met:** a review with a decision waiting shows it open, above In short (tests; no card with a real one was opened during the review).
- **Met:** an old review with no In short shows the first sentence of What changed. The review fixed sentences cut at a line's end; that fix is tested, and shows on the live page once it is released.

### 5. Decisions made along the way
- **The first sentence is read past a line's end.** The plan stopped it there, but many reviews wrap their lines, and M65's stopped at "best places in green,". *The review.*
- **"None." written as a bullet counts as nothing waiting.** At least nine old reviews have it that way and showed "Needs your answer: None." The card's page follows the same rule, so it changes there too. *The review.*
- **In short also works above an old numbered-list sheet.** Otherwise that one heading would have hidden the rest of the sheet. *The lead, on f261-01.*

### 6. What next
- **Factory:** the one hold-up here was tests the ticket didn't mention.
  > When a ticket folds or hides something on a page, have the plan list every test that clicks inside it, and say to open the fold first: F261's two failed attempts broke 12 browser tests that press an idea's buttons, and `tests/factory_dashboard/test_thread.py` wasn't in the ticket (`runner/instructions/task-writing.md`).
  > Simpler: in `factory_dashboard/sheet.py`, `_caught` sorts the findings in SQL and again in Python, and `_outcome` has a "report" case its last line already covers; keep one of each, about 8 lines less.
  > On the desk, show each To sign off row's In short and its "met / your check" count, so I can choose which card to sign off without opening each thread.

### 7. Left for later
- "ready to sign off" beside the plate's title: the plan doesn't list it, and the Sign off button already says it.

### 8. How the work went
- The new tests used tidy samples; the two faults on real pages came from how reviews are really written (wrapped lines, "None." as a bullet). Reading three live threads found both.
- The local model failed the page ticket twice, and Sonnet finished it in 10 minutes. Both failures were mostly older tests pressing buttons that now sit in a closed fold.

### 9. What clogged the factory line
- 1 h 34 min on two failed local attempts at f261-02. The fix is the first suggestion under What next.

<!-- runner report -->
<!-- /runner report -->
