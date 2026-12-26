# Review: F424, Read and edit a project's README from the Memory page

- **Status:** review round 1 done on 2026-12-26; four findings, two fixed by the review and two small ones left for you to plant; ready for your sign-off.

## Sign-off sheet

### In short
The Memory page now ends with the picked project's README: read it, edit it, and the runner saves it as you wrote it.
It does what the plan says and matches the mock-up.

### 1. What changed
- `README.md` is the last file under "This project", below the heading "For people · no job is told this", with Read it and Edit. A project with none says so, and Edit opens an empty box.
- Save works as for `project.md`: your text shows on its way, then the runner commits it on the project's main. Nothing checks what it says.
- Formatted now draws code blocks and tables, and joins wrapped lines into paragraphs, for every file on the page.
- The three tests that read Softfield's own README are gone, so no edit of it can stop the factory line.

Matches the mock-up. The pictures show the README closed; no picture shows it open or missing.

### 2. How to test it yourself
1. On your phone, open Memory with softfield picked and go to the bottom: README.md is under "For people".
2. Press Read it. The tables and commands scroll sideways inside themselves, and the page stays still. Try Raw too.
3. Press Edit, change a word, press Save: your text shows with "Saving at the runner's next pick".
4. After the next pick, reload: the README has your word, and Softfield's main has a commit "Memory: save README.md".
5. Pick another project: its own README shows.

### 3. Done when, as of now
- **Met:** the README is on the page, marked as written for people and told to no job (seen in the pictures of the live page).
- **Met:** tables and commands are drawn, and a phone's page doesn't scroll sideways (browser tests).
- **Met:** a changed README is committed alone on the project's main, whatever it says, a made-up command and a broken link included (tests).
- **Met:** a project with no README gets one by pressing Edit (tests).
- **Met:** no test of Softfield reads Softfield's README.
- **Your check:** how your real READMEs read when open on your phone, in the dark and light themes.
- **Your check:** a real save. Nobody has made one from the Memory page yet, for any file.

### 5. Decisions made along the way
- **Bullets typed with `*` or `+` are drawn as a list too.** Joining wrapped lines had run them together into one paragraph, and many READMEs use them. *The review.*
- **The page's intro now says you can edit the README.** It named only your own files and the project's rules. *The review.*
- **A save whose commit fails puts the old file back byte for byte.** It used to come back with its line endings changed. This covers `project.md` too. *The lead, on f424-01.*

### 6. What next
- **Factory:**
  - Small fixes:
    > On the Memory page, Formatted shows a quote typed over several lines as one paragraph per line; join them as it now does for plain text (`_blocks` in `factory_dashboard/memory.py`).
    > Let a review read one part of a long page: `softfield look page` stops at 40,000 characters, so F424's review never reached the README at the bottom of the Memory page; let the address name a section, such as `/memory#part-project` (`runner/look.py`).
  - A feature idea:
    > After I save a README on the Memory page, let me send it to GitHub with a button, instead of waiting for the project's next sign-off.

### 7. Left for later
- HTML in a README shows as text, and pictures show as their words, as planned.

### 8. How the work went
- All three tickets did what they said. The run-together bullets came from joining lines: the ticket's cases, like the tests, only had bullets typed with `-`.

### 9. What clogged the factory line
- 75 minutes went on the local model's one attempt at code blocks and tables, which timed out; Sonnet then did it in 8. It is the same kind of timeout as F401's and F301's.

<!-- runner report -->
<!-- /runner report -->
