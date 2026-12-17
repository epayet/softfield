# Milestone F180: The factory's memory: what it learns, where it keeps it, how you shape it

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f180-how-does-one-mould-their-taste-start`. Report: [`.softfield/reviews/f180-how-does-one-mould-their-taste.md`](../reviews/f180-how-does-one-mould-their-taste.md).
> Planted by the owner on 2026-10-28.

## Notes
How does one mould their taste in the factory

### From F307: On a regular project using claufe regularly Claude updates… (merged by the lead on 2026-11-26)
On a regular project using claufe regularly Claude updates it's memory as you go and do things that are more to your style. Is something similar happening when using the factory to do projects? Do we have a factory memory or something? Global and local to projects? Should it suggest adding things to it's memory at review time the same way it suggests to plant cards? Could that memory or taste be looked at and changed? From all work I've done with the factory what benefits would something like that do give some good examples. What am I missing out by not using Claude "normally" in terms of workflow improvements. This leads into my idea to manage and influence global engineering taste but should be controlled and memory is not just about that could be product or other stuff?

On the thread, 2026-11-26: "I also want a one off backfill from all lessons learned so far for me to review and approve, colud be as many points as relevant take the time you need to go through all"; "The weekly review could also suggest changes to it for me to review, not just the reviews"; "Read only is fine, but i need to be able to see it in a dedicated page. It should be clear which part is project specific and which part is factory wide, the project picker will change what project memory is shown."

On the thread, 2026-11-30: "the owner preferences should be patchable. What i mean is that i want softfield shipped with instructions for leads and devs to work, but the preferences of the person using softfield can be managed separately. I don't want to ship softfield with MY personal preferences, or if i do, they should be swappable with someone else's. I still want to reach a point where the factory improves itself, with control from the owner, and every owner is different. shipping with one set of opinions is fine as long as it's clear"

On the thread, 2026-12-01: "it would be good to separate owner preferences with softfield and owner generic engineering preferences / taste, both with a default. I have a personal generic engineering taste file I would like to import that has nothing to do with softfield but want to be able to have preferences there too"; "I'll move the config folder into its own git, maybe even managed by softfield under a new project at some point".

On the thread, 2026-12-10: "the button 'keep' for a forget suggestion is a bit confusing, should it be forget instead? same for change. an edit button would be nice if i want the suggestion, but tweak it a bit. i would also like a button to talk about a suggestion, 'ask the lead' … also since this is markdown, i wonder if it could be formatted nicely, like github preview button? … what's the best way to go about changing it beyond the suggestions, edit manually and send? chat through planning?"

## Outcome
The factory remembers what you approve, and you can see all of it. Reviews, planner replies, the weekly report and a one-off backfill of every lesson so far suggest memory lines. You keep or drop each one with one press, the runner writes it into the right file at once, and a Memory page shows everything every job is told, factory-wide and for the project you pick. Built on [ADR 59](../adr/59-the-factory-remembers-what-you-approve.md).

## Done when
- `/memory`, last in More, shows "Waiting for you", then Your preferences, Shipped with Softfield and This project (the picker's project: its `project.md`, `.softfield/developer.md`, `AGENTS.md`). Each file shows who reads it, when it last changed, its word count and its text
- a kept `you` line lands in `~/.config/softfield/owner.md` and an `engineering` line in `~/.config/softfield/engineering.md` (each started from the author's default the first time), and Softfield's repo doesn't change
- every Claude job and every developer reads your `engineering.md` (or the default), and a project's own rules come after it
- the author's `owner.md` holds only preferences, clearly labelled as one person's example; its craft is in `lead.md` and its dashboard taste in Softfield's `.softfield/project.md`
- the daily backup also copies your preference files
- switching the picker to travel-companion changes This project only
- Keep on a Remember line shows it on its way at once. After the runner's next pick, the line is at the end of the file under `## Remembered`, dated and sourced (committed on main for a project's file), and it is gone from Waiting for you
- Keep on a Forget or Change whose words match no line, or several, says why on its plate and changes nothing
- Drop takes a line off Waiting for you for good, and the file doesn't change
- a review's lessons can end with a Remember line drawn as a memory plate, not as a Plant idea. A planner reply's `remember` point is drawn the same way on its thread
- the backfill's lines (every lesson so far, checked against today's files) wait on the Memory page for you
- Claude jobs the runner starts no longer read Claude Code's own memory, and F194's mock-up lesson is in `lead.md`
- a plate's main button reads its verb (Remember, Forget, Change); Edit lets you change a Remember's or a Change's words before it's written; Ask the lead sends your question about a line to a thread, and the plate says where
- Read it shows each file formatted, with a Raw tab, and says your own files can be edited by hand

## Decisions
- **D1. The suggestion line** (ADR 59 item 2): one quoted line, `> Remember (<scope>): <the rule>`, `> Forget (<scope>): <the start of a line>` or `> Change (<scope>): <the start of a line> → <the new line>`. `<scope>` is `you` (working with you, `owner.md`), `engineering` (your engineering taste, `engineering.md`) or a project's registered name (`softfield`, `travel-companion`). Parsing and checking it is `runner/memory.py`'s job, never redone elsewhere: `suggestions(text: str, source: str) -> list[Suggestion]`, where `Suggestion` is a frozen dataclass (`id`, `verb`, `scope`, `text`, `old`, `source`). Ids are `<source>/r<n>` (`f290/r1`, `backfill/r14`, `report-2026-11-23/r2`, `f180/m512/r1`); the `r` keeps them apart from F164's idea ids.
- **D2. Which file a scope writes** (`memory.target(scope, conn) -> Path`, ADR 59 item 1). `you` is always your own `config.author_override("owner.md")` (`~/.config/softfield/owner.md`), and `engineering` your own `config.author_override("engineering.md")`, never the package's defaults in `runner/instructions/author/`. When your file doesn't exist yet, the first Keep copies the package's default there, then applies the line. A project's name is that project's `.softfield/project.md`. Only these two kinds of file are ever written. The shipped craft and the developers' notes stay the lead's (lead.md, "Developers' notes").
- **D3. The `remember` request** (ADR 59 item 3), in `runner/requests.py` beside `PLANT`: subject the suggestion id. Its value is JSON `{"keep": true | false, "verb", "scope", "text", "old"}`, posted to the project whose file changes: the factory's project for `you` and `engineering` (your own files), the named project for a project's scope (`memory_vals` in `factory_dashboard/milestones.py`). `memory.from_request` checks the value as a line is checked. Keep calls `memory.apply(path, suggestion, today, default=None) -> str`, where `default` is the package's copy a missing own file starts from. Remember appends `- <text> (owner, <date>, from <source in words>)` under `## Remembered`, creating the heading at the end if it's missing. Forget and Change act on the one line starting with `old` (whitespace and a leading `- ` ignored), else the result is the refusal ("no line starts with …", "3 lines start with …"). For a project, a commit of that file alone, `Memory: <verb> <id>`. Your own files are outside Softfield's repo. When their folder is a git repo of its own, the runner commits the one file there, with the same message. Otherwise there is no commit, and D12's backup keeps the history. Drop changes nothing: its result is "dropped". No Claude job.
- **D4. A suggestion's state** comes from its latest `remember` request, as F164 D3 does for ideas: none means waiting; open means on its way (dashed orange); done means kept, dropped or refused with the result's words. `memory.state(conn, suggestion) -> str` owns it, and the plate and the page both read it.
- **D5. Where suggestions come from** (`memory.waiting(conn, factory_repo) -> list[Suggestion]`, every one not yet kept or dropped):
  - stored sign-off sheets (their sections in `_IDEA_SECTIONS`, read by `sheet_memories(sheet, key)` in `factory_dashboard/milestones.py`), source the card's short key
  - planner replies: a point whose `outcome` is `remember` carries the line in its `action` (a leading `> ` is added when missing, as `_remembered` in `runner/planner.py` and `memory.reply_suggestions` do; the thread's plates read the same function, the review found), source `<thread>/m<message id>`, the id of the lead's message row
  - `.softfield/reports/*.md` in the factory's repo (F59 D5), source `report-<monday>`
  - `.softfield/memory/backfill.md` in the factory's repo, source `backfill`
- **D6. The plate**: `_partials/memory_line.html`, shaped like `_partials/idea.html` (F164), its left edge the new `--memory` token (joins `:root` in `factory_dashboard/static/dashboard.css`, both themes). The tag reads `Remember · you · owner.md` (the verb, the scope, the file `_memory_file` names). The plate is drawn by `memory_plate` in `factory_dashboard/milestones.py`. Change shows the old line struck through above the new. Keep and Drop each post a `remember` request. One plate everywhere: the review sheet, the thread, the Memory page and the weekly report. `review_ideas` in `factory_dashboard/milestones.py` skips memory lines, so they never show as Plant ideas.
- **D7. The page** shows three parts after Waiting for you, each named for whose it is (ADR 59 items 1 and 5):
  - **Your preferences:** `owner.md` (working with you), `engineering.md` (your engineering taste, read by the developers too) and `known-range.md`. A file you don't have yet shows the author's default, labelled "The author's, shipped as a default: your first Keep, or your own file put in its place, makes it yours"
  - **Shipped with Softfield:** `lead.md`, `rules.md`, `task-writing.md` and the package's `developer.md`, "the same for every owner; changed through Softfield's own cards"
  - **This project**, which follows the picker
  The page is `factory_dashboard/memory.py`, an `APIRouter` like `factory_dashboard/overview.py`, `GET /memory` with `templates/memory.html`, `picker_to="/memory"`. It is listed last in `more_pages` in `templates/base.html` ("what every job is told: factory-wide and this project's"). The F281 width steps in `dashboard.css` count the More pages, so they grow by one. The files are listed by `memory.files(home, repo) -> list[MemoryFile]` (path, scope, who reads it, last change from `git log -1 --format=%cs`, words, text). That is the same list `prompts.brief` and `prompts.developer_instructions` read, so a test fails if the two drift apart. The page shows a word count in `--warn-ink` when `owner.md` is over 4,000 words, `engineering.md` over 1,000 or a `project.md` over 2,000 (ADR 59 item 7).
- **D8. Builds on, and makes removable:** it builds on F164's quoted lines and request pattern, the owner request queue, F59's reports and ADR 41's instruction files. It replaces `.softfield/tasks/later/f127-02-who-reads-what.md`, which f180-06 removes. It turns off Claude Code's per-folder memory for factory jobs (f180-02). No table and no setting is added.
- **D9. Claude Code's own memory off** (ADR 59 item 6): `claude_env` in `runner/claude.py` sets the switch Claude Code reads to turn its auto memory off for every job the runner starts, and the setup job's command in `runner/setup.py` gets it too. The ticket checks the switch's name against Claude Code's own docs before writing it. The one entry (`mockups-draw-pictures-in-html`, F194: draw a mock-up's pictures as plain HTML, script only for behaviour inside a function, never a browser global like `top` at a script's top level) becomes a line in `lead.md`'s "Planning room".
- **D10. Who builds:** 01, 02, 03, 05, 06, 08, 09, 11, 12 and 13 are the lead's (`runner/` and the instructions are protected, and new pages went to the lead in F59 D9). 04 and 07 go to developers: each follows `_partials/idea.html` and its tests. 10 is a stretch for a developer.
- **D11. The split** (ADR 59 item 8), one lead ticket, before the backfill. Each line of `runner/instructions/author/owner.md` goes to one of three places:
  - **craft** (another owner would want it the same way) moves into `lead.md`, in the section(s) of the roles that need it (`SECTIONS` in `runner/prompts.py`)
  - **Softfield's own product taste** (how its dashboard looks and reads) moves to Softfield's `.softfield/project.md`
  - **engineering taste**, true of any code (low ceremony, simplest structure first, the splits turned down), moves to a new `runner/instructions/author/engineering.md`, the shipped default, at most 1,000 words, opening with the same kind of label
  - **a preference about working together** stays, and the file's opening says plainly that these are one person's opinions, shipped as an example, and how to make them yours
  Nothing is lost: every line lands somewhere, and the ticket lists where each one went.
- **D13. Your engineering taste reaches every job** (ADR 59 item 1). `engineering.md` (yours, else the default, via `_authors` in `runner/prompts.py`) is part of every Claude job's brief, right after `owner.md`, and of a terminal lead session. It is also in the developers' `instructions`, after the package's rules and before the project's files (`developer_instructions`), so the project's own rules win. To bring your own taste file, put it at `~/.config/softfield/engineering.md`, or link it there. There is no import step.
- **D12. Your files are backed up** (ADR 59 item 9): `runner/backup.py` also copies `owner.md`, `engineering.md` and `known-range.md` from `~/.config/softfield/`, when they exist, into the backup folder at each daily copy, keeping as many copies as for the database.
- **D14. The button is the verb** (owner, 2026-12-10: "'keep' for a forget suggestion is a bit confusing"). A plate's main button reads Remember, Forget or Change, and Remember again, Forget again or Change again after a refusal. It posts the same `remember` request as Keep does today. Drop stays: it means "not this one".
- **D15. Edit before you keep.** Remember and Change get an Edit button. It opens the line's words (a Change's new line) in a box on the plate, with "Remember this" or "Change to this" and Cancel. Sending posts the same `remember` request with your words in `text`. The runner already applies the value's words, not the source's (`memory.from_request`), so it needs no change. A Forget has no Edit: its words only find the line. An empty box can't be sent.
- **D16. Ask the lead about a suggestion.** Every waiting plate gets "Ask the lead". It opens a box for your question. Sending posts a `plan_message` (the thread's own request) to the suggestion's thread: a review's goes to that card, a reply's to its thread, and the backfill's and a report's to the general thread. The text starts by quoting the suggestion line, and the value carries `about: <suggestion id>`. The plate then shows "Asked the lead · <your first words> · <the thread> ›", and its other buttons stay. The lead answers there, and may give a `remember` point with a better line (the planner prompt already allows it, f180-03). You then keep the new one and drop the old one. Nothing new in the runner: `planner.message` reads `text` and `comments` only (the ticket checks that the extra key is ignored).
- **D17. Read it, formatted.** Read it shows the file as it is now, so a line you keep appears after the runner's next pick writes it. It shows the file formatted by default, with headings, quotes, lists, bold, code and links, and Formatted · Raw tabs to see the Markdown as typed. The formatting is `memory_html(text)` in `factory_dashboard/memory.py`: heading lines and `> ` quotes itself, everything else through `_to_html` in `factory_dashboard/milestones.py` (lists, bold, code, links, escaped). No Markdown library is added, and `_to_html` doesn't change, so the review sheets look as they do. Your own files carry one more line: "This file is yours: change it in any editor. The next job reads it as it is."
- **D18. Suggestions in plain words.** A memory line is read by you before any job reads it. The review, report and planner briefs (`REVIEW`, `REPORT`, `PLANNER` in `runner/prompts.py`) say: write it as a rule a person reads without the code, with the why in a few words, and a code name only in brackets after the plain words. A lesson only Softfield's code can hold (which functions a new request kind must join) is a quoted plant for a check, not a memory line.
- **D19. Changing memory beyond the suggestions:** your own files (owner.md, engineering.md) you edit by hand, in your editor and your config repo. The next job reads them, with no step in between. A project's project.md and Softfield's shipped files change through a thread: say it on any card, or Ask the lead on a line. You get back a `remember` point or a plan. The page stays read only (ADR 59 Q2).
- **Settled with the owner (2026-11-30):** your preferences are yours and swappable. Softfield ships the author's preferences as a labelled example, and a kept line never writes into the package. One file of your own replaces the example whole, with no patch layered on top.

## Split (f180-11)
Where each line of the old `owner.md` went. `owner` = `runner/instructions/author/owner.md`, `engineering` = `author/engineering.md`, `lead` = `lead.md`, `project` = Softfield's `.softfield/project.md`.
- "Asked only for" → owner
- "Low ceremony" → engineering
- "Challenge the owner" → owner
- "Brainstorms" → owner
- "CPU temperature" → owner
- "LM Studio settings are the owner's" → owner
- "The owner wants to learn how the workflow performs" → owner
- "Expected against actual, first" → project
- "Savings are shown in dollars" → project
- "The dashboard (owner, 2026-10-02)" → project
- "What's running comes first" → project
- "Priorities (owner, 2026-10-02)" → project
- "Steering from the planning room comes first" → project
- "The owner's note sessions" → owner
- "Planning sessions" → owner
- "Product work is on hold" → project
- "Reviewing an ADR with the owner" → owner
- "Every problem comes with a suggested fix" → owner
- "Show what the owner asked for at once" → project
- "A planted idea wants an answer" → lead (Planning room)
- "Planning is worth Opus" → lead (Planning room)
- "Never lose the owner's data" → lead (Planning room)
- "Never send the owner to another page to write "go"" → lead (Planning room)
- "No terminal commands on the dashboard's pages" → project
- "Reordering is drag, then one send" → project
- "The board's order is the only order" → lead (Tickets)
- "When a session must close something, it closes it" → lead (Your own work)
- "Who builds what" → lead (Plan)
- "Mock-ups before UI tickets" → lead (Planning room), merged into its existing mock-up line
- "Factory theme" and its four sub-lines → project (lead's theme line now points there)
- "The factory is optional" → lead (Authority)
- "Local model failing? Find out why" → lead (Escalations)
- "The local model's trade-offs" → owner (it names this machine's settings)

## Replan (f180-05)
Checked against `runner/memory.py`, `runner/requests.py`, `runner/planner.py`, `factory_dashboard/milestones.py` and `thread.py` as merged. Changed:
- D3: `everywhere` is no longer a scope (own scopes `you`/`engineering` post to the factory's project, via `memory_vals`); `memory.apply` takes a `default` and `memory.from_request` checks the value.
- D5: names the real readers (`sheet_memories`, `_remembered`, `_remember_plate`) and the reply source id (`<thread>/m<message row id>`).
- D6: the tag reads `Remember · you · owner.md`; the plate is `memory_plate`.
- f180-06: Context names those helpers, and says `memory.waiting` and `memory.files` are still to add.
- f180-08: `memory.files` comes from f180-06, not f180-01.
- f180-09, f180-10, f180-12, f180-13, f180-16: nothing (they name only existing names or their own files).

## Before and after
- `/memory`
- `/milestones/f290-runner-loop-py-is-6-500`
- `/planning/f180`
- `/memory?project=softfield`

Mock-ups: [`.softfield/cards/f180-mockup/memory.html`](f180-mockup/memory.html), and for D14 to D17 [`.softfield/cards/f180-mockup/suggestion-actions.html`](f180-mockup/suggestion-actions.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | memory-lines-and-keep | lead | 6 | 11 | D1–D4 |
| 02 | claude-memory-off | lead | 3 | – | D9 |
| 03 | reviews-and-replies-suggest | lead | 4 | 01 | D1, D5 |
| 04 | memory-plate-on-the-review | developer | 4 | 01 | D4, D6 |
| 05 | replan | lead | 2 | 01, 03 | – |
| 06 | memory-page | lead | 6 | 04, 05 | D5, D7, D8 |
| 07 | memory-plate-on-the-thread | developer | 3 | 03, 04 | D5, D6 |
| 08 | weekly-report-suggests | lead | 4 | 06, f59-02, f59-03 | D5 |
| 09 | the-backfill | lead | 7 | 06, 11 | D1, D5, D11 |
| 10 | remembered-lines-link-back (stretch) | developer | 2 | 06 | D7 |
| 11 | preferences-apart-from-craft | lead | 4 | – | D11 |
| 12 | back-up-your-preferences | lead | 2 | – | D12 |
| 13 | engineering-taste-for-every-job | lead | 3 | 11 | D13 |
| 18 | the-button-is-the-verb | developer | 2 | – | D14 |
| 19 | edit-before-you-keep | developer | 4 | 18 | D15 |
| 20 | ask-the-lead-about-a-suggestion | developer | 4 | 19 | D16 |
| 21 | read-it-formatted | developer | 3 | – | D17, D19 |
| 22 | suggestions-in-plain-words | lead | 2 | – | D18 |
