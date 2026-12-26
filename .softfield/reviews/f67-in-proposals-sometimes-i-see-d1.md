# Review: F67, key points say what they ask of you

- **Status:** review round 1 done on 2026-12-26; three should-fix, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
A proposal's key points now come as information, then what needs a look, then your choices, which you answer by tapping an option.
It matches its plan and mock-up; no real proposal uses it yet, because the lead only started being asked for kinds today.

### 1. What changed
- Information is a plain numbered line. "Needs a look" has a yellow edge and "Your choice" an orange one, and a line above the points says what each means.
- A choice shows 2 to 4 options with the lead's pick already pressed. Leave it and you agree; tap another and Approve gives way to "Send 1 change back", with room for a few words.
- The flag icon is now the words "Changes an earlier decision", and the lead is told never to write "D2" or a ticket number in place of words.
- Older proposals look as they did, flag icon included.

### 2. How to test it yourself
1. Send the lead a message on any card's thread that leaves something open between two options, and wait for its new proposal.
2. Open the proposal's review page: information comes first, then the yellow boxes, then the orange choices.
3. Tap an option that isn't the lead's pick: "Send 1 change back" replaces Approve. Tap the lead's pick again: Approve returns.
4. On your phone, step through the points with ▶: the same order, one at a time, with options big enough to tap.
5. Open a proposal from before today, such as F357's: it looks as before.

### 3. Done when, as of now
The card has no Done when list; these are its Outcome's lines.
- **Met:** each key point shows what it asks of you, information first, on a phone and on a wide screen (tested in a browser with a sample proposal).
- **Met:** a choice is a tap, and the lead's pick counts as agreed when you leave it.
- **Met:** every edge colour is explained on the page, and no flag icon shows on a point that has a kind.
- **Your check:** the first real proposal with kinds. None of the 744 stored replies with proposals has one, so whether the lead sorts its points well, and leaves the codes out, is still to be seen.

### 5. Decisions made along the way
- **A planted idea keeps the option you agreed to.** Its card's notes are made from the key points, and the option would have been lost; they now end with "Chose: …". *The review.*
- **"Plant and build" plans have no choices.** They are approved without you, so the lead settles each one itself and says so. The other option was to hold the plan for you, which is what a question does. *The review.*
- **A pick left unsent on an older draft is dropped** when the new draft doesn't offer that option. It would otherwise be sent without showing on the page. *The review.*
- **A point without a kind, among others that have one, is a plain box beside the "Needs a look" ones.** *The lead, on f67-02.*

### 6. What next
- **Factory:**
> When a new project is being set up, let the setup's open questions come as choices I can tap, with the lead's pick pressed: runner/instructions/bootstrap.md still shows key points without a kind.
> Let me tap an option on a thread's question points too, as I can on a proposal's choices, instead of writing a comment.
> Simpler: in factory_dashboard/templates/proposal.html, let one rule in dashboard.css show an open comment box, and remove the script's five lines that set its display by hand (about 5 lines saved).

### 7. Left for later
- Two options with the same label can't be told apart in what you send back. The lead has no reason to write that, so nothing checks for it.

### 8. How the work went
- Both tickets passed at their first attempt, in about 8 minutes of agent time. The three faults were all outside the page the tickets described: planting an idea, "Plant and build", and a draft that changed while your pick waited in the browser tab.

<!-- runner report -->
<!-- /runner report -->
