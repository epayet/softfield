# Review: F335, README: start commands first, Highlights, a guide page, and pictures

- **Status:** reviewed again on 2027-01-02 (sign-off round 2), waits for the owner's sign-off.

## Sign-off sheet

### In short
The README is now one short page: the commands to start, eight Highlights, three pictures and what you need. The rest is in a new guide.
The Memory page draws the README's pictures. It matches the plan, your draft (one line corrected to stay true) and the mock-up.

### This round
- **"Remove the barely tried on other computer":** gone, with the whole "Status" and "Known gaps" sections. To test: read the README. Ticket: f335-04.
- **"I can't see images from our memory markdown preview?":** the Memory page now draws the pictures a project's README names, when they are files of that project. To test: unfold `README.md` at the end of the Memory page and tap a picture. Ticket: f335-05.
- **"Phrase a bit less strong that Claude is mandatory":** the Highlights say it makes good use of one subscription and can run on Claude alone, still local first. "What you need" says "Today the lead runs on it". A local model as the lead is its own card, F461. Ticket: f335-04.
- **"Control from a phone and leave the factory on and get notifications":** it is the first Highlight, here and in "What Softfield is". Ticket: f335-04.
- **"Maybe highlights?":** yes, "Highlights", and no claim to be different from other tools. Ticket: f335-04.
- **"What's the doc not installed in package thing, should we solve that?":** `docs/` is for people and is read on GitHub; the installed copy has only the page the jobs read. One place sent you to a missing file, `softfield doctor`, and it now gives the web address. To test: run `softfield doctor` where notifications aren't set up. Ticket: f335-03.
- **"I wonder if the readme can be shorter":** from 324 lines to 107. What left it is in `docs/guide.md`, with its words. Ticket: f335-04.

### 1. What changed
- The README is a third of its length: what Softfield is, Start, Highlights, three pictures, how it works, what you need, and links to the rest.
- `docs/guide.md` is new: setup's questions, the first project, every day, settings, always on, updating, uninstalling, and working on Softfield.
- The Memory page draws the README's pictures whole inside the reading box, and a tap opens one full size. Pictures on other sites stay as their words.
- `softfield doctor` gives a web address for the phone's steps, which works on an installed copy. Matches the mock-up (the card's own pictures show the README folded).

### 2. How to test it yourself
1. Read the README from the top, as someone new would. Check that the eight Highlights say what you meant.
2. Open the Memory page on your phone, pick softfield, and unfold `README.md` at the end. Scroll to "What it looks like": the three pictures show whole. Tap one: it opens full size in a new tab.
3. Do the same on your computer.
4. Skim `docs/guide.md` and check that nothing you wanted on the first page ended up there.
5. After the sign-off, open the repo's page on GitHub, on a computer and on your phone: the pictures show, and the links to the guide work.

### 3. Done when, as of now
- **Met:** the commands from install to a running factory come right after the opening lines, with what they need and the safety warning beside them.
- **Met:** "Highlights" covers every point of your note, each true of today's code, and claims nothing about other tools.
- **Met:** the README shows three pictures of the dashboard, with no other project in them.
- **Met:** `docs/what-softfield-is.md` makes the same points at more length.
- **Met:** the README has 107 lines, against 324 on 27 December, and `docs/guide.md` holds what left it.
- **Met:** `softfield doctor` gives a web address for the phone's steps, and a test fails if that page moves.
- **Met:** the Memory page shows the README's pictures. Tests measure them on a phone and a computer, and the live dashboard serves all three.
- **Your check:** the Highlights say what you meant, and the README is short enough.
- **Your check:** the pictures look right on your phone, on the Memory page and on GitHub.

### 5. Decisions made along the way
- **A picture opens in a new tab.** Your rule keeps links inside Softfield in the same tab, so you never lose your page. A picture alone has no menu to come back with, and the cards' pictures already open this way. The other option is the same tab, then Back. *The lead, on f335-05.*
- **"What you need" says OpenCode or pi comes with Softfield.** Your draft listed OpenCode as something to get; since 30 December `softfield setup` installs both. *The review.*
- **The guide's table lists only the six questions setup asks.** Its row on OpenCode or pi is now a sentence: setup picks OpenCode, and you change it in the settings file. *The review.*
- **"What stays different is above" is gone from "What Softfield is".** It pointed at the section that is now "Highlights". *The review.*

### 6. What next
- **Factory:**
  - Two small things about the README's pictures, still open from the first review:
    > Test the two functions in `docs/pictures/take.py` that keep my other projects out of the README's pictures (`without_others` and `private`), and type-check the script, because the repo is public and nothing notices today if a change breaks them.
    > Take the README's phone picture again from a planning thread where I approved the plan myself and the lead showed a mock-up, because today's shows a plan approved on its own and a lead that couldn't open its mock-up (`PICTURES` in `docs/pictures/take.py`).
  - Simpler code, in a file this card touched:
    > Simpler: in `factory_dashboard/memory.py`, `text_html` and `formatted_html` each find where the "Remembered" section starts and ends with their own lines, and only one of them skips code blocks; make it one function both call, about 5 lines less.
  - An idea that follows from this card:
    > When a card changes how the Overview, the Board or a planning thread looks, let its review say that the README's pictures are out of date, so I know when to take them again.

### 8. How the work went
- Three lead tickets by Sonnet, each merged at the first attempt: 13 minutes of work and $1.59 in all.
- The draft waited six days, and two decisions on OpenCode and pi came in between. The ticket followed the draft, so the README went back to the older facts.

<!-- runner report -->
<!-- /runner report -->
