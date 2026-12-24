# Review: F401, Edit your own memory files and a project's rules on the Memory page

- **Status:** reviewed on 2026-12-24 (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
You can now edit your three files and a project's rules on the Memory page; the runner writes them at its next pick.
It does what the plan says and matches the mock-up, after two fixes by this review.

### 1. What changed
- `owner.md`, `engineering.md`, `known-range.md` and the picked project's `project.md` have an Edit button. It opens the raw text in a box with Save and Cancel; the line saying where the file is stays.
- After Save, the file shows your new text with the dashed edge until the runner writes it.
- Your rule holds: while a Remember, Forget or Change you pressed is on its way to a file, its Edit is off and says why.
- If the file changed after you opened it, nothing is overwritten. The page and the desk say why, and your text waits in the box.

Matches the mock-up, in the pictures taken with nothing being edited. The open box, held, saving and refused states have no picture; browser tests cover how they behave.

### 2. How to test it yourself
1. On your phone, open Memory and press Edit on `engineering.md`. Save stays off until you change something.
2. Move a line and press Save: your text shows with a dashed edge and "Saving at the runner's next pick".
3. After the next pick, reload: the file has your text.
4. Under Waiting for you, press Remember on a line for softfield. Further down, `project.md`'s Edit goes off at once and says why.
5. Press Edit on `owner.md`, change the file in a terminal, then Save. After the next pick, reload: "Not saved", with your text still in the box.

### 3. Done when, as of now
- **Met:** only your three files and the project's `project.md` have Edit (tests, and the live page's pictures).
- **Met:** the runner writes the whole text and commits a project's file alone on its main. It refuses an empty text, a link, another project's file or a file that changed meanwhile (tests).
- **Met:** a save on its way, a held file and a refused save each show as planned, also after a reload (tests).
- **Met:** a refused save's words reach the desk, and leave it when you save again (tests).
- **Your check:** a real save. Nobody has made one yet, so the live database has none to look at.
- **Your check:** the open box on your phone, in the dark and light themes.

### 5. Decisions made along the way
- **A box already open stays open when you press Remember for its file.** Turning its Save off could cost you what you typed. If you save, the runner refuses it and keeps your text. *The review.*
- **Saving a file again clears its earlier "not saved" from the desk.** The plan only said a refusal reaches the desk; it would have waited for a Dismiss. *The review.*
- **A save that changes nothing counts as saved, with no commit.** The other option was an error from git. *The lead, on f401-01.*
- **A forgotten project's waiting request holds no file.** No pick would ever apply it, so your file would stay held for good. *The lead, on f401-01.*

### 6. What next
- **Factory:**
  > On the Memory page, when I press Cancel on a save that was refused, let Edit open the file as it is now: today it opens my refused text again until I dismiss it on the desk (`memoryClose` in `factory_dashboard/templates/memory.html`).
  > On the Memory page, show when my save is written or refused without a reload: "Saving at the runner's next pick" stays until I reload, because the answer lands in the box that Save hides (`factory_dashboard/templates/memory.html`).
  > Simpler: `_where` in `runner/memory.py` and `home_path` in `runner/requests.py` are the same function; keep one and call it from both, about 6 lines less.
  > When a save on the Memory page is refused because the file changed, show me the lines that differ between my text and the file as it is now, so I can put them together before I press Save again.

### 8. How the work went
- The lead's half passed first time. The page's half failed twice on the local model: 20 minutes with no edit, then a 75-minute timeout that also changed a runner file it may not touch. Sonnet then did it in under 9 minutes.
- Both faults showed only after a second press on the same page: Remember then Edit, and Save again after a refusal. The tests checked each state on a freshly drawn page.
  > When a ticket adds a state to a page where another button can cause it, make "press that button, then look, without a reload" one of its Done when lines (`runner/instructions/task-writing.md`).

### 9. What clogged the factory line
- 95 minutes went on the two local attempts that merged nothing. A ticket with a script, styles, a template and browser tests is where the local model has failed before (F391).

<!-- runner report -->
<!-- /runner report -->
