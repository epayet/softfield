# Milestone F442: Reviews are stored without the runner's marker lines

> **State:** ready · **Origin:** review · **From:** F301 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
About 235 reviewed cards show the lines "<!-- runner report -->" and "<!-- /runner report -->" as text at the end of Lessons or What clogged the line: end a sheet's last section at that marker in `signoff_sections` (`runner/milestone.py`), and clean the sheets already stored.

## Expected outcome
A review's sheet is stored without the two marker lines, and the sheets already stored lose them by themselves. A review that only quotes a marker in a sentence keeps all its words: F301, A reviewed card's page opens on What changed, shows its five ideas again, where its pages stop at the first one today.

## Done when
- a review's last section is stored without the marker lines, in both forms of the sheet (f442-01)
- a marker quoted inside a sentence cuts nothing: F301's page and thread show five ideas (f442-01)
- `softfield report` replaces the numbers between the marker lines, never text that quotes them (f442-01)
- the pages read a stored sheet as it is, with no cut of their own (f442-02)
- all gates pass

## What I found (2026-12-26)
- **The pages were already fixed today.** The review of F261 (`c277fee1`, 11:58, after this idea was planted at 11:25) made `stored_sheet` in `factory_dashboard/sheet.py` cut every section at the marker when a page reads it. The stored sheets still hold the lines: 247 of 366 sheets, nearly all in `clogged` (135) and `lessons` (108).
- **That cut breaks F301.** It cuts at the marker's words anywhere, and F301's What next quotes them in its first idea (this card's note). `/planning/f301` draws one idea of five, and its first idea stops at 'show the lines "'. F301's is the only stored sheet with text after the marker.
- **Same slip in the report:** `with_report` in `runner/report.py` finds the first marker anywhere, so `softfield report` on F301's review would write the numbers into the quoted sentence and lose words.
- **The stored sheets clean themselves.** `sync_cards` in `runner/session.py` reads every card's review file again at each session start and stores its sheet, done cards included. Archived projects have sessions too (all of them on 2026-12-26 at 11:40). Only a forgotten project's (`duck-ascii-test`, one sheet) stays as it is, and no page shows it. So no migration and no clean-up command.
- **Why the markers are there:** the review writes both lines empty, and the runner fills the numbers between them later (`with_report`). They stay in the review files.

## Decisions
- **D1.** A marker counts only when it is alone on its line. `before_report(text: str) -> str` in `runner/report.py`, beside `REPORT_START`, returns the text above the first such line, its end stripped. `signoff_sections` uses it on each section's body, and `with_report` finds its markers by the same rule.
- **D2.** Retired in two steps: in f442-01 `stored_sheet` calls `before_report` in place of its own cut, so no page shows the lines while old sheets are still stored. f442-02 then removes the call.
- **Builds on** `sync_cards`, which stores the clean sheets; no migration, setting or page. **Removes** the cut `stored_sheet` makes at every page view (f442-02).

## Tickets
- f442-01-a-sheet-ends-at-the-marker-line (lead, as `runner/` is protected): D1, and D2's first step
- f442-02-pages-read-the-sheet-as-stored (developer): D2's second step
