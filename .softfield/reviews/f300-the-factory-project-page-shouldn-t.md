# F300 review: Projects page shows the card you already asked for

- **Status:** done, signed off by the owner on 2026-12-01.

**Status:** review round 1 done, nothing left open; waiting for your sign-off.

### 1. What changed
- A plate whose stack you already asked for no longer offers "Plant and ask the lead for a stack": coaster-ranker's now shows "You asked the lead · M13 · … · ready", a link to M13's thread.
- After a press, the plate says the request is on its way, with the dashed orange edge, even after a reload, until the runner's next pick.
- A crashed app (or a failed update) you already asked about shows its fix card in place of the fix button, keeps Run and Logs, and leaves Needs you.
- Matches the mock-up for coaster-ranker and coucou; no app is crashed tonight, so the crash plate is checked by the tests only (the review made it keep Run and Logs, as the mock-up does).

### 2. How to test it yourself
1. On your phone, open Projects: coaster-ranker's plate shows the M13 work order, and no plant button; tap it and M13's thread opens.
2. On coucou's plate, press "Plant and ask the lead for a stack", then reload: the on-its-way line stays, the button doesn't come back.
3. After the runner's next pick, reload: coucou shows its new card, "being planned".
4. When an app crashes, press "Plant and ask the lead to fix it" and reload: Needs you loses the crash, and the plate still has Run and Logs.

### 3. Done when, as of now
- **Met:** coaster-ranker's plate shows "You asked the lead · M13 · Run coaster-ranker from the Projects page in Docker, retiring bin/live · ready", linking to its thread, with no plant button (read on the live page).
- **Your check:** coucou still shows the button (live page); the press-and-reload half is tested, and is step 2 above.
- **Met:** a crashed app whose fix card is live shows that card instead of the fix button and has no Needs you line (tests; no crashed app tonight).

### 5. Decisions made along the way
- **A broken app keeps Run, Stop, Open and Logs beside its fix card.** f300-02 hid every button once a fix was asked; the mock-up keeps them, and a crashed app you've asked about may still need restarting. *The review.*
- **One partial draws "what you asked" for both plates.** The stack plate and the app row now include `_partials/asked_order.html`, instead of each copying the on-its-way line and the work order. *The review.*

### 6. What next
- **Factory:**
  > A full test run failed once on test_on_a_phone_the_arrows_come_back_under_the_top_bar in tests/factory_dashboard/test_thread.py and passed alone, so make its scroll wait for the page to settle before it measures the nav.
  > When a plate's plant was refused, show the refusal on the plate too, with the button, so I see why it came back.

### 8. How the work went
- Both tickets built in one evening on the local model; the second needed a retry after the full test run failed, and both followed the plan closely except for hiding a crashed app's buttons, which the mock-up would have caught had the ticket quoted it.

<!-- runner report -->
<!-- /runner report -->
