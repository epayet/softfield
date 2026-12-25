# Review: F199, The factory floor: a small strip on the Overview and a one-screen map

- **Status:** review round 1 done on 2026-12-25; seven findings, six fixed by the review and one small one left for you to plant; ready for your sign-off.

## Sign-off sheet

### In short
The Overview shows the floor as a small strip, and a new page, `/floor`, shows the whole factory as a map on one screen.
It matches the plan, and the map is drawn from the mock-up's own layout.

### 1. What changed
- On the Overview, the big floor is now a strip under Now and the Queue: one line saying what runs, six stops, about 175 px tall on a phone.
- "Open the map" shows every machine, belt and pile on one screen, upright on a phone or wide, with a Full screen button. Every planted card is one tile, in the board's order.
- A tap on anything on the map says what it is, with today's numbers and links. On a phone, "?" explains the colours.
- Replay moved to the map, and While you were away keeps its own choice of stretch. The old floor drawings are gone from the code.

### 2. How to test it yourself
1. On your phone, open the Overview: the strip is under Now and the Queue, and its line names what is running.
2. Press "Open the map" and hold the phone upright, then sideways: everything stays on one screen.
3. Tap Planted, a belt, a machine and a crate, then "?". Each opens a card; a tap elsewhere closes it.
4. Press Replay, then Play, then "Back to live".
5. On a computer, open the map and press Full screen, then Escape.

### 3. Done when, as of now
- **Met:** the strip has its six stops in one row, under 200 px tall on a phone, and changes without a reload.
- **Met:** the map fits one screen upright, sideways and wide, in light and dark. I also looked at it, on a phone's and a computer's size, with the 79 cards planted today.
- **Met:** a tap or Enter on every station, machine and belt opens its card, with numbers from the live factory.
- **Met:** Replay plays any stretch on the map, step by step, and "Back to live" returns to now.
- **Your check:** whether the map reads well at a glance on your own phone, and Full screen there. Where the browser doesn't allow it, the button isn't shown.

### 5. Decisions made along the way
- **An idle machine no longer says "3 merged today", nor the idle lead its next ticket.** The map's machines have less room, and the mock-up had neither. *The lead, on f199-03; the review removed the leftover code.*
- **Merged today shows its number only.** The old floor drew each merged ticket as a crate you could tap; the mock-up has just the count. *The lead, on f199-01.*
- **A tap on a zone (the lead, the reviewers, the developer bay) lists its machines and what each does.** On a phone some machines are too small to tap easily, and the zone around them isn't. *The lead, on f199-08.*
- **The Ripe card lists every ripe card, not the first ten.** You have 15 waiting, and the ticket asked for each. *The review.*

### 6. What next
- **Factory:**
  - A small fix:
    > On the map with several projects, the Ripe box shows "softfield · F121 ·…" with no title, because factory_dashboard/static/factory.js puts the project's full name first; leave the project out there, since the tap's card names it.
  - Less code:
    > Simpler: remove the "clog" part of the floor's document, which no page draws: _clog in factory_dashboard/line.py and clog in factory_dashboard/queries.py, with their tests, about 120 lines and some work saved at every 5-second refresh.
  - A feature idea:
    > When I tap Merged today on the map, list the tickets merged today, the latest first, each a link to its page; and when I tap the lead while it is idle, say which ticket it takes next.

### 7. Left for later
- Crates travelling along the belts, the Android widget and the version for your website are not in this card, as planned. The strip's data holds no card or ticket title, so both can use it.

### 8. How the work went
- The tap cards took four tickets. The first version showed the mock-up's fixed numbers, and its tests only checked that some words were there. The last ticket's tests compare the words with the live document.
- The checkpoints' nine findings were all real. They missed three more, fixed in this review: the phone's key had lost four colours, the Planted card had no merged counts, and two tests passed on an empty list.

### 9. What clogged the factory line
- The strip was built on 26 November but reached main on 25 December: its escalation, resumed after Claude's limit, wrote its decision in the wrong folder. F331 has fixed that.
- The local model spent 109 minutes on five attempts at the strip and the Full screen button without one edit. The bug-57 ticket, still in the queue, would have sent the strip to the lead at once.

<!-- runner report -->
<!-- /runner report -->
