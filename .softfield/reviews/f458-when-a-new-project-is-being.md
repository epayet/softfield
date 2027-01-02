# Review: F458, A new project's setup asks its open questions as choices you can tap

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
The lead that sets up a new project is now told to put its open questions in ADR 00's review as choices, with its pick pressed.
It matches the plan (there was no mock-up), but no project has been set up since, so the first one is yours to check.

### 1. What changed
- ADR 00's review should read like any other proposal: information first, then what needs a look, then each open question as buttons with "Lead's pick".
- Accepting with the pick left pressed needs no more work, because ADR 00 and the empty project are already built that way. Another option goes back to the lead, who reworks the setup.
- A question that stops the setup, such as npm missing on this computer, is still asked in writing on the conversation.
- Only the lead's instructions changed. The review page already drew choices, and a setup from a terminal still asks in the chat.

### 2. How to test it yourself
1. Start a small project from the Projects page and leave something open in the idea, such as who uses it or where it runs.
2. When the lead answers on its first card, read the few lines at the top: they name the choice that waits for you.
3. Open ADR 00's review. The question is under "Your choices" with "Lead's pick" pressed, and it isn't asked a second time in the conversation.
4. Tap another option: "Accept ADR" gives way to "Send 1 change back". Send it, and check that the lead's next answer follows what you chose.

### 3. Done when, as of now
- **Met:** the rule on the three kinds of key point is written once, and both the planner and the setup get it, on a first round and on a later one (tests). The planner's instructions read word for word as before.
- **Met:** the setup's guide asks for a kind on each of ADR 00's key points, and for a choice where the lead went ahead on an open question. A written question is only for what stops the setup.
- **Met:** the guide's example shows a choice with two options and a pick, and the runner reads it (test).
- **Met:** the review in the chat, for a project set up from a terminal, is unchanged.
- **Your check:** a real setup gives its open question as a choice, and follows the option you tap. The last setup ran on 23 December, before this change.

### 5. Decisions made along the way
- **The lines at the top of the lead's answer name ADR 00's choices by title.** The plan took open questions out of the conversation's points, and those lines were told to name only the points, so nothing there would have said a choice was waiting. *The review.*

### 6. What next
- **Factory:**
  - An idea that follows from this card:
    > When a new project's setup stops on a question with a short list of answers, such as "install Node, or use another stack", let me tap the answer in the conversation, as I can on the lead's other questions.
  - Older code in a file this card touched:
    > Simpler: `runner/instructions/bootstrap.md` lists what ADR 00's key points cover twice, in step 10 of "Both" and in item 6 of "From the Projects page"; let item 6 point at step 10, about 2 lines less and one place to change.

### 8. How the work went
- One lead ticket by Sonnet, right the first time for what it asked, in under 3 minutes. The one gap was in the plan: it moved the questions to another place without changing the sentence that announces them.

<!-- runner report -->
<!-- /runner report -->
