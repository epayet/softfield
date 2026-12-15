# Review: F394, Needs you back at the top of the Overview, gone when nothing waits

- **Status:** review round 1 done, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- Opening the Overview, Needs you is the first panel again, full width above Now and Queue, in its full hazard-yellow frame (the grey "calm" box from F97 is gone).
- When nothing waits on you, it leaves no trace: Now is the first panel, with no empty gap above it.
- Matches the mock-up.

### 2. How to test it yourself
1. On the phone, open the Overview while something sits on a desk (today: travel-companion 2, softfield 1, and two push failures). Needs you is the first panel, framed in yellow, and Now starts right under it on the first screen.
2. On the laptop, the same page: Needs you spans the full width above the Now and Queue pair.
3. Sign off or clear the waiting items (or wait for a moment with none): within 5 s Needs you disappears and Now moves up to the top, with no blank strip above it.
4. When something new lands on a desk, Needs you comes back at the top within 5 s, without reloading.

### 3. Done when, as of now
- **Met:** f394-01 merged (with its test fix f394-02).
- **Met:** with something on a desk, Needs you is the first panel in its hazard-yellow frame and Now follows it (live page and after pictures).
- **Your check:** on your phone, Now starts on the first screen under Needs you; with every desk clear, Needs you is gone and Now is first with no gap (the live database has items waiting, so this case rests on the tests).

### 5. Decisions made along the way
- **A new one-line CSS rule hides the empty poller.** The card's D4 assumed F97 had a hide rule to reuse, but the empty poller div was only harmless at the bottom; at the top it would leave the grid's 14 px gap, so `#live-needs-you:not(:has(#needs-you))` is hidden. The other option, moving the poller outside the grid, would have touched more layout. *Developer, f394-01.*
- **Tests put back in place.** f394-02 had pasted its new test into the middle of the Now heartbeat test; the review moved the readout checks back where they belong and made the empty-case check read the Overview, not /live. *The review.*

### 6. What next
- **Factory:**
  > Add a check that fails a ticket when a new test function is inserted inside an existing test's body, so assertions can't drift to a test with another name.

### 8. How the work went
- Both tickets went first try for $1.12, all on the local model. The one slip was a test inserted mid-function by f394-02: the code still passed, so only reading the test closely found it.

<!-- runner report -->
<!-- /runner report -->
