# Milestone F424: Read and edit a project's README from the Memory page

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f424-allow-reading-and-editing-a-project-start`. Report: [`.softfield/reviews/f424-allow-reading-and-editing-a-project.md`](../reviews/f424-allow-reading-and-editing-a-project.md).
> Planted by the owner on 2026-12-24.

## Notes
allow reading and editing a project readme from the memory page

## Plan (2026-12-24, revised 2026-12-25)
**Expected outcome.** The Memory page's "This project" part ends with the project's `README.md`: read it Formatted or Raw, press Edit, Save, and the runner commits it on the project's main at its next pick, exactly as written. Nothing checks what it says.

**Done when**
- on any project's Memory page, its README reads properly on a phone, tables and commands included, and is marked as written for people, not told to jobs
- a README changed there is on that project's main after the runner's next pick, whatever it says
- a project with no README gets one by pressing Edit and writing it
- no test of Softfield reads Softfield's README, so no edit of it can turn main red

**Revised 2026-12-25.** The owner: "Too many check for a readme I don't want a thing that automatically check what I put on my readme". Dropped: the check before a save, its `[checks] readme` setting, its refused state in the mock-up, and the exception to the rule on tests. Added: Softfield's own README tests go (D4).

### What the code does today (checked 2026-12-25)
- F401, The Memory page could let me edit my own files, is built: both its tickets are in `.softfield/tasks/done/`. It gives the `save_memory` request, the fingerprint, the held state, the box and the refused state. Its D1 leaves the README out, so F424 adds one file to it.
- `_save_memory` and `_write_memory` (`runner/requests.py`) take `path.parents[1]` for the project's folder, right for `.softfield/project.md` only; `file_name` (`runner/memory.py`) calls any project's key `project.md`. Both need the README's case. `held` already works by the exact subject.
- The page lists `memory.files` (`runner/memory.py`): what a job is told. No brief gives a job the README (`runner/prompts.py` never names it), so it needs its own label there.
- `_commit_alone` (`runner/requests.py`) commits with `--no-verify`: nothing tests a saved file. Three tests in `tests/runner/test_cli.py` read Softfield's README: the commands it names, its three install commands (F204 D1, D2) and its links (F332 D4). Left in, they would turn main red after a save they don't like, and hold Softfield's line. No other test reads the root README.
- Whether the other projects' tests read their README wasn't checked: a planner job can't open their folders.
- Formatted (`_blocks` in `factory_dashboard/memory.py`) draws headings, quotes, lists, bold, code and links. It has no code blocks or tables, makes each typed line its own paragraph, and takes a `# comment` inside a code block for a heading. Softfield's README has 3 tables, 7 code blocks and wrapped lines, so it would read badly.
- A push sends main up to a signed-off card's commit (`runner/push.py`), only for a project with an `origin`. So a saved README reaches GitHub with a later sign-off, not at Save. Before a push, `secret_problems` looks for passwords and keys in everything that goes out, the README with the rest; it stays.

## Decisions
- **D1. Which file:** `README.md` at the project's root, that exact name. No other doc, and not `AGENTS.md` (F401 D1 stands). A link is refused, as F401 does for `project.md`.
- **D2. Where:** last in "This project", under a thin heading "For people · no job is told this", as a `memory.MemoryFile` the page builds itself (`factory_dashboard/memory.py`), so `memory.files` stays the list of what jobs are told. "read by" says "people who open the repo". It has no budget. It is listed even when the file isn't there: "No README yet: press Edit to write one".
- **D3. The save is F401's `save_memory`,** with the subject `<project>/README.md`. `memory.editable` gives its path and None; `memory.held` holds it only for an open save of the same file, since no Remember writes it. A missing file's text is empty, so its `base` is the fingerprint of "". Commit message `Memory: save README.md`.
- **D4. Nothing checks what a README says** (owner, 2026-12-25). A save is written as it is. Softfield's three README tests go: two whole, and the README part of the one that also guards the links in `docs/`, which stays. The price: a renamed command or a moved file can leave the README wrong with nothing saying so.
  - What F401 refuses for every file stays, since it protects the owner's text and not its content: a file that changed after they opened it, and an empty text.
  - Turned down by the owner: running the README tests before a save.
- **D5.** Dropped with the check (it finished a save cut off between the write and the check).
- **D6. The words under it:** "Saved on <project>'s main." and, when the project has an `origin`, "It reaches GitHub with the project's next sign-off." The page reads that with `push.remote_of`.
- **D7. Formatted learns three things, for every file on the page:** code blocks between ``` fences (nothing inside them is formatted), tables (scrolling sideways inside themselves on a phone), and typed lines that follow each other joined into one paragraph. An image shows as its words, never loaded: the page fetches nothing from other sites. HTML in a README shows as text. Drawn in `factory_dashboard/memory.py`, no new dependency; Raw stays for the rest.
- **D8. Builds on and makes removable:** builds on F401's request, box and states, and on `_blocks`. Adds one request subject and no setting. Removes the three README tests, in 01.
- **D9. Who builds:** 01 is the lead's (`runner/` is protected), and takes the tests out too, so they are gone before the page can edit the README. 02 and 03 go to developers.

## Before and after
- `/memory`
- `/memory?project=softfield`

Mock-up: [`.softfield/cards/f424-mockup/readme.html`](f424-mockup/readme.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | save-a-readme | lead | 4 | – | D1, D3, D4 |
| 02 | readme-on-the-memory-page | developer | 4 | 01 | D1–D4, D6 |
| 03 | formatted-draws-code-and-tables | developer | 3 | – | D7 |
