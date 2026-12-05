# Review: F284, Run and Stop show what the app is doing, with its logs on its plate

- **Status:** done, signed off by the owner on 2026-12-05.

> **Status:** round 1 done, ready for your sign-off.

### 1. What changed
- **Run and Stop answer at once,** and the start or stop carries on in a process of its own. A refresh, a dashboard reload or a second press shows "Starting" again instead of offering Run. A press on a busy app does nothing.
- **A busy row says what is happening and keeps itself up to date:** "Building the image · 1 min 40 s · main 5e1d2c7", the build's last line, a pulsing hazard lamp and a dashed edge, until it settles. The runner's own rebuild after a merge shows as "Updating", with Open still there.
- **Logs opens under the row,** live every 5 s while open: the image build under "Build", then the app's lines. A failed start shows its build there too. "All lines →" leads to the logs page, which also shows the build, how long it has been at it, and "No lines yet" instead of an empty box.
- The pictures show every app settled (Stopped or Running), so no busy row or open box is in them; the browser test checks those. The settled rows match the mock-up. The review rebuilt most of the logs box, which didn't open and polled Docker while hidden.

### 2. How to test it yourself
1. On the phone, open Projects and press Run on a stopped app: the row turns to "Starting · Building the image" with a time that counts up every 5 s, and no Run button.
2. Pull to refresh while it builds: the row still says Starting, with the build's last line.
3. Press Logs: the box opens under the row with the build's lines. Leave it open until the app runs: it stays open, and the app's lines appear under "App". Press Logs again to close it.
4. Open "All lines →": the logs page says how long the build has been going, until the app runs.
5. Run an app whose image won't build (or one already failing): the row says Stopped, and Logs shows why.

### 3. Done when, as of now
- **Met:** D1, D5: Run and Stop answer at once from a process of their own; a press on a busy app starts nothing.
- **Met:** D2, D3, D4: the record, the "stopping" and "updating" words, and the kept build log.
- **Met:** D6: the busy row and its own refresh. It never ran on the real page before this review (see 8).
- **Met:** D7, D8: Logs in the plate, and the logs page's build lines and time. Both were rebuilt in the review.
- **Your check:** a real start, a refresh during the build, and the box on your phone.

### 5. Decisions made along the way
- **The logs box starts closed, busy or not, and stays as you left it through the row's refresh.** The build drew a busy row's button as open over a closed box; the ticket asked for a press to open it. *The review.*
- **An updating row keeps Open and says "the old app still answers"** instead of repeating the commit, as the mock-up's travel-companion row. *The review.*
- **A failed start's build shows whenever the last build of the checked-out commit failed**, from the result file, on a stopped app too. D7 asked for it and the build had left it out. *The review.*
- **The box and the logs page draw their lines from one small partial;** the box no longer asks for the whole logs page. *The review.*

### 6. What next
- **Factory:**
  > On the Projects page, open the Logs box by itself when I press Run, so I see the build start without another tap.
  > On the Projects page, when a start fails, say "Didn't start" on the row with the build's last line, not just Stopped.
  > Simpler: in `runner/stacks.py`, `state`, `_busy_state` and `_is_running` each run and parse `docker compose ps` themselves; one `_ps(stack)` helper would save about 12 lines.

### 8. How the work went
- f284-02 and f284-03 passed their tests at the first attempt but neither worked in a browser: the row's refresh was held by an old `liveIdle` bug, and the box had no script at all. Their tests read attributes, never pressed anything. A UI ticket whose Done when says "pressed, it opens" needs a browser test in its `tests:`; the review added one.
- The local model copied the mock-up's sample literally (`data-tail="duck"` became "the name's first word"). Tickets that point at a mock-up should say which values are examples.

### 9. What clogged the factory line
- Nothing: each ticket passed at its first attempt (f284-02 in 30 min, f284-03 in 36 min on the local model).

<!-- runner report -->
<!-- /runner report -->
