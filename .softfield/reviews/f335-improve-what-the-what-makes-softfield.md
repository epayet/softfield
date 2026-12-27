# Review: F335, README: start commands first, what makes Softfield different, and pictures

- **Status:** reviewed on 2026-12-27, waits for the owner's sign-off.

## Sign-off sheet

### In short
The README now opens with the commands to start, then what makes Softfield different, then three pictures of the dashboard.
It matches the plan and the draft you approved, but for two sentences corrected to stay true (no mock-up).

### 1. What changed
- The commands from install to a running factory come right after the opening sentence, with what they need and the safety warning just below.
- "What makes it different" has seven points that cover all ten of your note.
- "What it looks like" shows the Overview, the Board and a planning thread on a phone, all from Softfield's own project. A script can take them again.
- "What Softfield is" makes the same points at more length.

### 2. How to test it yourself
1. Before you sign off, open the three pictures in `docs/pictures/`: the repo is public, and a sign-off sends them to GitHub. Check that you are happy for anyone to see them.
2. Look at the phone picture in particular: it is F412's thread, where the plan was approved on its own and the lead says it couldn't open its mock-up.
3. Read the README from the top to "Status", as someone new would. Check that the seven points say what you meant.
4. After the sign-off, open the repo's page on GitHub, on a computer and on your phone, and check that the pictures show and can be read.

### 3. Done when, as of now
- **Met:** the commands from install to a running factory come right after the opening lines, with what they need and the safety warning beside them.
- **Met:** "What makes it different" covers every point of your note, each true of today's code, after one correction by this review.
- **Met:** the README has three pictures of the dashboard. This review opened each one, and none names another project.
- **Met:** `docs/what-softfield-is.md` makes the same points at more length.
- **Your check:** the seven points say what you meant, and you are happy to publish the pictures.
- **Your check:** the pictures show well on GitHub, on a computer and on a phone.

### 5. Decisions made along the way
- **"You approve every plan" now adds "unless you plant an idea to be built without asking".** Plant and build does exactly that, and the phone picture shows it. "What Softfield is" says it too. *The review.*
- **"Text files that every job reads" became "that the jobs read".** Your taste in code and your way of working don't go to the same jobs. *The lead, on f335-01.*
- **The Memory page shows the README's phone picture as its words in italics, like the other two.** It showed the picture's raw HTML. *The review.*

### 6. What next
- **Factory:**
  - Two small things about the pictures:
    > Test the two functions in `docs/pictures/take.py` that keep my other projects out of the README's pictures (`without_others` and `private`), and type-check the script, because the repo is public and nothing notices today if a change breaks them.
    > Take the README's phone picture again from a planning thread where I approved the plan myself and the lead showed a mock-up, because today's shows a plan approved on its own and a lead that couldn't open its mock-up (`PICTURES` in `docs/pictures/take.py`).
  - An idea that follows from this card:
    > When a card changes how the Overview, the Board or a planning thread looks, let its review say that the README's pictures are out of date, so I know when to take them again.

### 8. How the work went
- Two lead tickets, each merged at the first attempt: Sonnet wrote the words in 3 minutes for $0.41, Opus took the pictures in 4 minutes for $1.73.
- Both faults were in what surrounds the README: a way of planting the draft forgot, and the Memory page, which also shows the README.

<!-- runner report -->
<!-- /runner report -->
