# Review: F67, key points say what they ask of you

- **Status:** reviewed again on 2026-12-26 after your message; three should-fix, all fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
A proposal's key points come as information, then what needs a look, then your choices, all in the same box; only the edge's colour and a few words differ.
It matches its plan and the second mock-up, and the lead has used it on 25 replies since this morning.

### This round
- **"The grey boxes don't show as the other boxes":** information now has the same box, text colour and Comment… button as the rest, with a grey edge and the words "For your information". On your phone the box no longer comes and goes as you step.
- **"Comment box is different too":** the text box under information, "Needs a look" and your choices is now the same: same text size, spacing and yellow border.
- **To test:** open the review page of F372's plan, On its way rows say how long ago you sent them, on your phone. Step from point 1 to point 3 and tap Comment… on both.
- **Ticket:** f67-03, then three small fixes by this review.

### 1. What changed
- Every key point is a box that says what it asks: a grey edge for information, yellow for "Needs a look", orange for "Your choice". A line above the points explains the colours.
- A choice shows 2 to 4 options with the lead's pick already pressed. Leave it and you agree; tap another and Approve gives way to "Send 1 change back", with room for a few words.
- The flag icon is now the words "Changes an earlier decision", and the lead is told never to write "D2" or a ticket number in place of words.
- Older proposals look as they did, flag icon included. Matches the mock-up; the pictures show an approved plan, so they have no Comment… button or open comment box.

### 2. How to test it yourself
1. On your phone, open the review page of F372's plan and step through its points with ▶: the box stays put, and only the edge and its words change.
2. Tap Comment… on point 1 (information) and on point 3 (needs a look): the same button and the same comment box. Tap Comment… again to close each one.
3. On the next proposal with an orange choice, tap an option that isn't the lead's pick: the same comment box opens, and "Send 1 change back" replaces Approve. Tap the lead's pick again: Approve returns.
4. Open a proposal from before today, such as F357's: it looks as before.

### 3. Done when, as of now
The card has no Done when list; these are its Outcome's lines and what you asked for since.
- **Met:** each key point shows what it asks of you, information first, on a phone and on a wide screen.
- **Met:** a choice is a tap, and the lead's pick counts as agreed when you leave it. The lead has offered nine real choices so far.
- **Met:** every edge colour is explained on the page, and no flag icon shows on a point that has a kind.
- **Met:** no key point the lead has sorted by kind so far cites a decision's or a ticket's number.
- **Your check:** information boxes and their comment boxes no longer stand out from the others, on your phone.

### 5. Decisions made along the way
- **The words "For your information" are a lighter grey than the mock-up's.** They are small, and easier to read that way. *The developer, on f67-03.*
- **The Note box beside Approve keeps its grey border.** You named the points' comment boxes, and that corner of the page belongs to F450, Approve a plan with a note. The other option was a yellow border there too. *The review.*
- **A planted idea keeps the option you agreed to.** Its card's notes are made from the key points, and the option would have been lost; they now end with "Chose: …". *The review.*
- **"Plant and build" plans have no choices.** They are approved without you, so the lead settles each one itself and says so. The other option was to hold the plan for you, which is what a question does. *The review.*
- **A pick left unsent on an older draft is dropped** when the new draft doesn't offer that option. It would otherwise be sent without showing on the page. *The review.*

### 6. What next
- **Factory:**
> When a new project is being set up, let the setup's open questions come as choices I can tap, with the lead's pick pressed: runner/instructions/bootstrap.md still shows key points without a kind.
> Let me tap an option on a thread's question points too, as I can on a proposal's choices, instead of writing a comment.
> Simpler: in factory_dashboard/templates/proposal.html, let one rule in dashboard.css show an open comment box, and remove the script's lines that set its display by hand (about 5 lines saved).

### 7. Left for later
- Two options with the same label can't be told apart in what you send back. The lead has no reason to write that, so nothing checks for it.

### 8. How the work went
- The plain information line was built as the first mock-up drew it, and only looked wrong on real proposals. The second mock-up put today and proposed side by side, with the comment boxes open.
- The developer's ticket passed at its first attempt, but its own test had fixed a wrong size in place (the small label above the comment box had grown too). The new test compares the three kinds with each other.

<!-- runner report -->
<!-- /runner report -->
