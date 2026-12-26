# Milestone F401: The Memory page could let me edit my own owner.md and…

> **State:** done · **Area:** factory · **Origin:** review · **From:** F180 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f401-the-memory-page-could-let-me-start`. Report: [`.softfield/reviews/f401-the-memory-page-could-let-me.md`](../reviews/f401-the-memory-page-could-let-me.md).
> Planted by the owner on 2026-12-17.

## Notes
The Memory page could let me edit my own owner.md and engineering.md in place, so I can tidy or reorder kept lines without a terminal. From F180's review. -- or any other file. i like that it tells me where the file is if i want to edit it myself. having the ability to edit in place and press save would also be good. it shouldn't be possible if there are other changes coming up though as it will clash in the runner, if i accepted any other change above

## Plan (2026-12-17)
An Edit button on the Memory page's files you may change: the raw text opens in a box, Save sends it to the runner, which writes it at its next pick, as it writes a kept line today. Save is held while a Remember, Forget or Change for that file is on its way (the owner's rule), and the runner also refuses a save when the file changed after you opened it (a terminal edit, another tab), keeping your text on the page. The path line stays.

### What the code does today (checked 2026-12-17)
- The page is read only by design: F180 D19 and ADR 59 Q2 ("(a), read only"). `factory_dashboard/memory.py` draws it; `templates/memory.html` says "Your own files you can edit by hand" and, on your own files, "This file is yours: change it in any editor (<path>)".
- The dashboard writes no file anywhere (no `write_text` in `factory_dashboard/`): every change is an `owner_requests` row the runner applies at its next pick (`apply_requests`, `runner/requests.py`), which can be most of an hour away.
- A kept line: `_remember` in `runner/requests.py` → `memory.target(scope)` → `memory.apply`, which reads the file as it is then. Your own files: written, and committed alone only when `~/.config/softfield/` is a git repo. A project's `.softfield/project.md`: committed alone on that project's main (`_commit_alone`), restored on a failed commit; refused when it's a link.
- Where a clash really is: a Remember appends to whatever the file holds, so it never overwrites an edit; a Forget or Change finds its line by its start and is refused when the edit removed it. The clash the owner means is the other way: a whole-file save written over a line the runner kept after the page was opened. Holding Save while a keep is on its way covers the page; a fingerprint of the text you opened covers everything else (a terminal edit, a second tab, a keep that landed while you typed).
- Live on 17 Dec: nothing waits; `owner.md` 852 words of 4,000, `engineering.md` 374 of 1,000 (both yours), `known-range.md` 4,338 words, still the author's default.
- F388 D1 made sure no test reads a project's `project.md`, and `HOOK_SKIPS` (`runner/checks.py`) lets its commit skip the hook, so a save there can't turn main red.
- A new request kind that carries the owner's words joins `owners_words` and `_WORKED` (`runner/requests.py`) so a refusal reaches the desk, the dashboard's list of kinds (`factory_dashboard/requests.py`) and the Queue page's `Way` (`factory_dashboard/queue.py`).

## Decisions
- **D1. Which files have Edit:** your own `owner.md`, `engineering.md` and `known-range.md` (saving the author's default makes the file yours, as a first Keep does), and the picked project's `.softfield/project.md`. Not the files shipped with Softfield (`lead.md`, `rules.md`, `task-writing.md`, `developer.md`): they are the package, the next release overwrites them, and they change through Softfield's cards. Not a project's `.softfield/developer.md` (the lead's notes, with their budget) or `AGENTS.md` (the repo's code rules, which tests and tickets read): those change through a ticket. Same two kinds of file a kept line writes (F180 D2), plus `known-range.md`.
- **D2. Save is a request, the runner writes** (one writer, as a keep): kind `save_memory`, posted to the factory's project for your own files and to the project for its `project.md` (as `memory_vals` does). Subject the file's key: `you`, `engineering`, `known-range` or the project's name. Value JSON `{"text": <the whole new text>, "base": <fingerprint of the text you opened>}`. The fingerprint is `memory.fingerprint(text) -> str` (sha256 of the text, in `runner/memory.py`), read by both the page and the runner. The path is `memory.editable(key, conn) -> tuple[Path, Path | None]` (the file and the default it starts from), built on `memory.target`.
- **D3. The runner refuses a stale save:** when the file's text now (the default's, for a file you don't have yet) doesn't match `base`, the result is "not saved: <file> changed after you opened it", the file untouched. An empty text is refused ("an empty file isn't saved: to start over, delete it by hand"). Otherwise it writes the text (ending in one newline) and commits as a keep does: your own files only in a git folder, a project's file alone on its main with the same restore on failure, link refused. Commit message `Memory: save <file>`. Result `saved in <path>`.
- **D4. Save is held while something for that file is on its way** (owner, 2026-12-17): an open `remember` request whose scope writes that file, or an open `save_memory` for it. The page shows Edit greyed with why ("A Remember for this file is on its way: edit after the runner's next pick"). `memory.held(conn, key) -> str | None` owns the rule, the page only reads it. A Remember pressed while a save is on its way still goes (it applies after the save, at the same pick, oldest first), so the plates above aren't held.
- **D5. Your words are never lost:** a refused save shows on its file as "Not saved: <why>", with the box open and your text in it, and Save sends again against the file as it is now. It also reaches the desk through `owners_words` (F31 D9). While a save is on its way, the file shows your text with the dashed on-its-way edge and "Saving at the runner's next pick", and no box.
- **D6. The page:** Edit beside "Read it" on each editable file; the box is the raw text, monospace, as tall as the file up to the screen, with Save and Cancel (44 px buttons). Save is off until the text changes. The path line stays and gains the way in: "This file is yours: press Edit, or change it in any editor (<path>). The next job reads it as it is." A project's `project.md` says "Saved on <project>'s main". The lede's "Your own files you can edit by hand" becomes "You can edit your own files and this project's rules here or by hand". Picture: `.softfield/cards/f401-mockup/edit-in-place.html`.
- **D7. Builds on, and makes removable:** builds on the owner request queue, `memory.target`, `_commit_alone` and the on-its-way edge; it replaces F180 D19's "the page stays read only" (ADR 59 Q2), the owner's call of 2026-11-26 now changed by them. Nothing becomes removable: no table, no setting, no file.
- **D8. Who builds:** 01 is the lead's (`runner/` is protected). 02 goes to a developer: it follows the plate's request buttons (`_partials/memory_line.html`, `memory_vals`) and the Edit box of F180 D15.

## Before and after
- `/memory`
- `/memory?project=softfield`

Mock-up: [`.softfield/cards/f401-mockup/edit-in-place.html`](f401-mockup/edit-in-place.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | save-memory-request | lead | 5 | – | D1–D5, D7 |
| 02 | edit-on-the-memory-page | developer | 4 | 01 | D4–D6 |
