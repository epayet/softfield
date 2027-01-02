# Review: F481, Signing a card off also closes its conversation when nothing in it waits

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
When you press Sign off, the card's conversation leaves your desk too, unless something in it still waits for you or for the lead.
It matches the plan; there was no mock-up, because no page changes.

### 1. What changed
- After a Sign off, a conversation with nothing left in it moves to Archived on Planning as "signed off", and its "your answers are wanted" notice goes. Nothing is added to the conversation.
- It stays on your desk when the lead asks you something, a proposal is open or sent back, your message has no answer yet, or the lead's reply couldn't be read.
- It also stays when the lead replied after you pressed Sign off, since you may not have seen that reply.
- If closing the conversation ever goes wrong, the card is signed off all the same and the run's log says the conversation stayed open.

### 2. How to test it yourself
1. On this card's own conversation, write something that needs no work, such as "Thanks, nothing else", and wait for the lead's answer.
2. If the answer asks you nothing, press Sign off on this card. After the runner's next pick, open Planning on your phone: the conversation is gone from your desk and sits first under Archived, as "signed off · archived N min ago".
3. Write on that conversation again: it comes back to your desk.

### 3. Done when, as of now
- **Met:** a sign-off archives a conversation that ends with a lead's reply asking nothing, as "signed off", and clears its notice (tests, with a card's full name as the dashboard sends it). No card has been signed off since this merged, so it hasn't happened on your own data yet.
- **Met:** the conversation stays in each of the plan's five cases: a message or a job still waiting, a question, an open or sent back proposal, a reply after the press, a reply that couldn't be read (tests).
- **Met:** a new message on a signed-off card opens its conversation again (tests).
- **Your check:** sign off a card you have talked about since its review, then see on Planning that its conversation is under Archived as "signed off" and gone from your desk.

### 6. What next
- **Factory:**
  - Older code in a file this card touched:
    > Simpler: `_clear_out` in `runner/requests.py` archived the conversations settled before F31, once per database, and ran on mine on 8 October 2026; remove it with its step in `ONCE_STEPS` (`runner/metrics.py`) and its tests in `tests/runner/test_planner.py`, about 40 lines less in the runner.
  - An idea that follows from this card:
    > When a conversation stays on my desk after I signed its card off, say why on its row ("signed off, its plan still waits for your approval"), so I know what is left to answer.

### 8. How the work went
- One lead ticket, right the first time. Two of its tests couldn't fail, though: they still passed with the code broken on purpose, because the press and the runner's pick had the same time, and because the test card's name was already short. The review fixed both.

<!-- runner report -->
<!-- /runner report -->
