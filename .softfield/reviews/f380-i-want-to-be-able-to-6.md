# F380 review: Plant and build in the fast lane, from a Plant box that stays simple

**Status:** reviewed, round 1: two should-fix findings and one nit fixed by the review, two nits reported only. Waits for your sign-off.

### 1. What changed
- The Plant box now asks **Then**: Ask the lead, Build or Just plant, with a **Fast lane** switch under it and one send button that says what it will do ("Plant and build · fast lane"). The line under it explains only the way you chose.
- A fast-lane plant stars its thread, so the lead answers it next. Built, its plan is approved as "Approve and go first": the card goes first on the board with the lane's mark, and the thread says "in the fast lane". Asked, or held for you, the desk item says Approve first puts it in the lane.
- Coming tags a waiting plant "build", "build · fast lane" or "ask · fast lane"; Just plant's button is outlined and its lane switch dashed.
- Matches the mock-up (the pictures show the box as it opens, Ask chosen). The live database has no fast-lane plant yet, so the tags and the lane approval were checked in the tests.

### 2. How to test it yourself
1. On your phone, open /planning, type a small note, tap **Build**, then **Fast lane**: the button turns striped and reads "Plant and build · fast lane". Send it.
2. Coming shows the note tagged "build · fast lane". After the runner's next pick its thread is starred, and its reply is the next planning reply.
3. Once the plan is approved on its own, the card is first on /board with the fast lane's mark, and the thread's runner line ends "in the fast lane".
4. Plant another note with Ask the lead and Fast lane: the desk item for its reply says Approve first puts it in the lane.
5. Tap **Just plant** after switching the lane on: the lane goes off and dashed, and the button is outlined.

### 3. Done when, as of now
- **Your check:** on a phone, Build plus Fast lane reads "Plant and build · fast lane" with the lane's stripe, and the line explains that way only (tested in the browser tests; the pictures show the box as it opens).
- **Met:** the plant shows in Coming tagged "build · fast lane"; at the runner's pick its thread is starred, so F333's order writes its reply next.
- **Met:** the plan approved on its own goes first on the board with `**Fast lane:** yes`, and the thread's runner line says "in the fast lane".
- **Met:** a held plan's desk item says it was planted for the fast lane and Approve first puts it there; so does a refused automatic approval.
- **Met:** Ask the lead with Fast lane reads "Plant and ask the lead · fast lane", stars the thread, and its desk item says Approve first puts it in the lane.
- **Met:** Just plant's underline is a thin grey bar, its button outlined, the lane switch off and dashed.
- **Met:** Ask the lead, Build without the lane, and Just plant send the same values as before.

### 5. Decisions made along the way
- **A lane build with no ticket to run is approved as plain, and its thread says nothing of the lane.** F224 approves such a plan as plain; saying "in the fast lane" would be untrue. *The lead, on f380-01.*
- **A refused automatic approval of a lane plant also says Approve first puts it in the lane,** not only a held one. *The lead, on f380-01.*
- **Picking Just plant switches the lane off, and it stays off when you go back to Ask or Build.** Nothing runs under Just plant, and a lane that came back on its own would spend work you didn't choose. *The developer, on f380-02.*
- **Coming reads a plant's way through the runner's own readers** (`planner.builds`, `lanes`, `asks`) instead of its own copy, so the page and the runner can't disagree. *The review.*

### 6. What next
- **Factory:**
  - The floating Bottom plate sits over the Plant box's "Just plant" segment in the phone picture.
    > On /planning on a phone, the floating Bottom plate covers the Plant box's Just plant segment: keep the plate clear of the box, or hide it while the box is on screen.
  - The fast lane on a review's idea plate is in the card's Later.
    > Let me switch on the fast lane on a review's idea plate too, like the Plant box, so a fix I like goes first without opening its card.
  - Show the lane once it is set.
    > On the Factory now tile, say when the next planning reply is a fast-lane plant's, so I can see my starred note jumped the line.
  - Route big dashboard tickets earlier (see 9).
    > Send a developer ticket of difficulty 5 or more that builds a page from a mock-up straight to Claude Sonnet, since F380-02 spent 96 minutes on two local attempts before Sonnet did it in 10.

### 8. How the work went
- The lead's runner ticket (f380-01) passed first time, with tests for build, ask, refused and no-ticket cases. The page ticket's tests were thinner: one always-true assertion, fixtures without the `ask` the box really sends, and an edited old test that dropped a check. The review tightened them.
- The developer carried the mock-up's `proposed` class and its copy of the panel's corner ticks into the real page.
  > Add a check that fails when a page's CSS uses a class only found in `.softfield/cards/*-mockup/`, so mock-up scaffolding can't reach a real page.

### 9. What clogged the factory line
- f380-02 waited 96 minutes on the local model (76-minute timeout, then 20 minutes with no edit) before Claude Sonnet finished it in 10. Fix: the routing plant under 6.

<!-- runner report -->
<!-- /runner report -->
