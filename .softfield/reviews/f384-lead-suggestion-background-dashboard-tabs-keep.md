# Review: F384, hidden dashboard tabs stop polling

- **Status:** review round 1 done: one should-fix sent to a developer (f384-02); the next round reads it.

### 1. What changed
- A dashboard tab you aren't looking at now asks for nothing but the version check (every 10 s): `/planning` went from 42 requests a minute to 6, the Overview from 29 to 6, a thread from 30 to 6, the board from 17 to 6.
- With notifications allowed, a hidden tab takes one slow look every 30 s, so a new Needs-you item still notifies within about half a minute; a look up to 5 minutes after the last still counts as news.
- Coming back to a tab, the top bar, the planning desk, a thread, the board and an "Asked" line update at once. The Overview, the line, the queue, proposals and the Projects page still wait for their next tick (up to 5 s): f384-02 fixes that.
- A hidden tab still loads a new version by itself unless you typed or selected something.

### 2. How to test it yourself
1. On the computer, open `/planning`, switch to another tab for two minutes, and watch the dashboard's CPU: it stays near idle.
2. Meanwhile, plant a card from the phone: the notification arrives within about half a minute.
3. Switch back to the `/planning` tab: the desk shows the new card at once.
4. Do the same on the Overview once f384-02 has merged: Needs you and Now update the moment you switch back.

### 3. Done when, as of now
- **Met:** a hidden tab makes no live request except `/version` and, with notifications allowed, one `/live` every 30 s (browser tests on `/`, `/planning`, a thread, `/board` and `/queue`).
- **Met:** with notifications not allowed, a hidden tab makes no `/live` request.
- **Met:** a new Needs-you item that appears while hidden notifies within about 30 s (tested on `/` and `/planning`).
- **Not yet:** coming back, the top bar and the planning desk, threads, the board and an "Asked" line update at once; the Overview, the line, the queue, proposals and the Projects page wait up to one tick. Ticket f384-02.
- **Met:** a hidden page still loads a new version by itself unless something would be lost.
- **Met:** the card's Notes hold the before and after counts for `/`, `/planning`, a thread and `/board`.
- **Your check:** the CPU of the dashboard with several tabs in the back, and a notification from a tab long hidden in Chrome.

### 6. What next
- **Factory:**
  > Show a brief "caught up" flash on the parts of a page that changed while its tab was hidden, so coming back I see what moved.

### 7. Left for later
- The top bar's poll now also asks `/live` each time a scroll or selection hold ends on a visible page: one extra request per scroll pause, small next to what hidden tabs save, and lighter once f324-04 moves it to `/live/bar`.

### 8. How the work went
- The plan assumed F265's catch-up covered every live part, but F265 had wired only the planning page and threads; the ticket's one coming-back test used `/tickets`, so the Overview's gap passed unseen. A coming-back test per live page, parametrized like the hidden test, would have caught it.
  > Add a check that every hx-trigger waiting on window.liveIdle() also listens to live-resume, so a new live part can't forget to catch up.

<!-- runner report -->
<!-- /runner report -->
