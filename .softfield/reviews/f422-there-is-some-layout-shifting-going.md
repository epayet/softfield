# Review: F422, Run and Stop on the Projects page no longer make the page jump

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
An app's row on the Projects page keeps one height and its buttons their places, from Run to Stop.
It matches the plan and the mock-up, after the review fixed a row that still stuck out of its plate on a phone.

### 1. What changed
- Open or Run, Stop and Logs are always there, in the same places. One you can't press is switched off instead of removed, and Logs no longer blinks while an app builds.
- What the app is doing sits on one line, cut with "…" when it is too long. Only a crash, a failed update or a failed press adds lines under the buttons.
- An open Logs box is 12 lines tall from the start, so its lines arriving push nothing down.
- On a phone, the row stays inside its plate, even under a long project name such as epayet.github.io. That last case is the review's fix.

Matches the mock-up. The phone picture was taken before the review's fix, so it still shows the rows of epayet.github.io and travel-companion passing their plates' edge.

### 2. How to test it yourself
1. Open Projects on your phone and look at epayet.github.io: its app row ends inside its plate, and Pause sits under the name.
2. Press Run on a stopped app. Its Logs box opens once, then nothing under it moves while the app builds and starts, and Logs doesn't blink.
3. When it runs, Open has taken Run's place. Press Stop: the row says Stopping, then Stopped, at the same height.
4. Do the same on a computer, where the row is one line: the three buttons stay where they are.

### 3. Done when, as of now
- **Met:** from Stopped through Run pressed, Starting, Running, Stop pressed and Stopping, the row's height and its three buttons' places are the same, measured in a browser at a phone's and a computer's width, with Docker replaced by a stand-in.
- **Met:** the row stays inside its plate on a phone with a long build line, a long crash reason, a long work order or a long project name, in the list and in the Archived bay.
- **Met:** a building app's own refresh, every 5 seconds, hides no button and changes no word.
- **Met:** an open Logs box has the same height with no lines, one line or fifty, and scrolls inside.
- **Your check:** a real Run and a real Stop, with Docker, move nothing but the Logs box opening, on your phone and on a computer.

### 4. Decisions waiting for you
- **Should Run still open the Logs box?** You were asked this while planning and approved the plan with the box opening, so that is what was built. It is the one jump left, about 260 px. I recommend leaving the box closed, since the row now says what the app is doing and for how long. The cost is a tap on Logs to follow the build on a phone. Keeping it as it is needs nothing from you; to change it, plant the first idea under "What next".

### 5. Decisions made along the way
- **Pause drops under a project's name when both don't fit on one line.** The name and Pause side by side were what pushed the row out of its plate on a phone. The other option was breaking the name in the middle of a word. *The review.*
- **A crashed app's line in Needs you wraps too.** A long crash reason there can't make the page scroll sideways on a phone. *The lead, on f422-01, the app row keeps its height.*

### 6. What next
- **Factory:**
  - The one jump left, if you agree with the recommendation above:
    > On the Projects page, pressing Run leaves the app's Logs box closed, because the row now says what the app is doing and for how long, and the box opening is the last thing that moves the page.
  - Seen beside this card while it was planned:
    > In the Archived bay on the Projects page, Forget should switch on by itself once the app has stopped, without a reload.
  - Older code in a file this card touched:
    > Simpler: in `tests/factory_dashboard/test_projects.py`, five tests of the Logs box each spell out the same steps to open the page and press Logs; make it one small helper, about 15 lines less.

### 8. How the work went
- The tests were green while the real page was still wrong: their project's name wraps at its hyphen, and the real epayet.github.io doesn't. The picture of the real page showed it, and the test now uses that name.
- The checkpoint after the Logs box ticket was useful: its test measured the box before the new lines had arrived, and a small ticket fixed that the same day.

<!-- runner report -->
<!-- /runner report -->
