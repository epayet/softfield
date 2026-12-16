# Review: F384, hidden dashboard tabs stop polling

- **Status:** review round 2 done: f384-02's fix is in and the review tightened its test; nothing left to fix. Ready for your sign-off.

### 1. What changed
- A dashboard tab you aren't looking at now asks for nothing but the version check (every 10 s): `/planning` went from 42 requests a minute to 6, the Overview from 29 to 6, a thread from 30 to 6, the board from 17 to 6.
- With notifications allowed, a hidden tab takes one slow look every 30 s, so a new Needs-you item still notifies within about half a minute; a look up to 5 minutes after the last still counts as news.
- Coming back to a tab, everything live on it updates at once: the top bar, Needs you and Now on the Overview, the floor, the planning desk, a thread, the board, the queue, a waiting proposal, a busy app row and a sent project order.
- A hidden tab still loads a new version by itself unless you typed or selected something.

### 2. How to test it yourself
1. On the computer, open `/planning`, switch to another tab for two minutes, and watch the dashboard's CPU: it stays near idle.
2. Meanwhile, plant a card from the phone: the notification arrives within about half a minute.
3. Switch back to the `/planning` tab: the desk shows the new card at once.
4. Do the same on the Overview: hide it, press Pause on the phone, switch back: the top bar says "Paused" the moment the tab shows, without waiting 5 s.

### 3. Done when, as of now
- **Met:** a hidden tab makes no live request except `/version` and, with notifications allowed, one `/live` every 30 s (browser tests on `/`, `/planning`, a thread, `/board` and `/queue`).
- **Met:** with notifications not allowed, a hidden tab makes no `/live` request.
- **Met:** a new Needs-you item that appears while hidden notifies within about 30 s (tested on `/` and `/planning`).
- **Met:** coming back, every live part and the top bar ask at once (browser tests on `/tickets` and the Overview with the clock stopped, so only coming back can ask; the other parts' triggers are pinned in their page tests).
- **Met:** a hidden page still loads a new version by itself unless something would be lost.
- **Met:** the card's Notes hold the before and after counts for `/`, `/planning`, a thread and `/board`.
- **Your check:** the CPU of the dashboard with several tabs in the back, and a notification from a tab long hidden in Chrome.

### 5. Decisions made along the way
- **The Projects page catches up through `live-resume` only.** Its own "tab shown" listener ran the same fetch a second time on every return, once `live-resume` covered it too. *The review.*

### 6. What next
- **Factory:**
  > Show a brief "caught up" flash on the parts of a page that changed while its tab was hidden, so coming back I see what moved.
  > Add a check that every hx-trigger waiting on window.liveIdle() also listens to live-resume, so a new live part can't forget to catch up.

### 7. Left for later
- The top bar's poll now also asks `/live` each time a scroll or selection hold ends on a visible page: one extra request per scroll pause, small next to what hidden tabs save, and lighter once f324-04 moves it to `/live/bar`.

### 8. How the work went
- The plan assumed F265's catch-up covered every live part, but F265 had wired only the planning page and threads; round 1 caught the gap, and one developer ticket closed it on its first attempt.
- The coming-back browser test passed with the fix removed: Playwright's installed clock keeps running, so the regular 5 s poll did the catching up within the wait. The review now stops the clock after hiding the page and checked the test fails without the fix.
  > Remember (engineering): a test that something happens "at once" stops the clock first, and is seen to fail without the change.

<!-- runner report -->
<!-- /runner report -->
