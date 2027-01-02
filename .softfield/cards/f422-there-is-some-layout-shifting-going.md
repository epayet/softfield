# Milestone F422: Run and Stop on the Projects page no longer make the page jump

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f422-there-is-some-layout-shifting-going-start`. Report: [`.softfield/reviews/f422-there-is-some-layout-shifting-going.md`](../reviews/f422-there-is-some-layout-shifting-going.md).
> Planted by the owner on 2026-12-24.

## Notes
There is some layout shifting going on on the projects page when doing docker stuff rum button etc

## Expected outcome
On the Projects page, pressing Run or Stop changes words, colours and which buttons are switched on, never the size of the app's row. The plates under it move only when a Logs box opens or closes, or when an app breaks and has a reason to show.

## Done when
- From Stopped through Run pressed, Starting, Running, Stop pressed, Stopping and back, the app row keeps one height and Run/Open, Stop and Logs keep their places, on a phone and on a desktop (f422-01).
- While an app builds, its row stays inside its plate on a phone, however long the build's line is (f422-01).
- While an app builds, Logs no longer blinks at each 5-second refresh (f422-01).
- An open Logs box is 12 lines tall from its first moment, whatever it holds (f422-02).

## How to test
1. Open Projects on the phone and press Run on a stopped app: its Logs box opens once, then nothing under it moves until you close the box.
2. Press Stop: the row says Stopping, then Stopped, at the same height.

## What I found (2026-12-24)
Read in the code, not measured in a browser (a planner job has none); f422-01's test measures it before the fix.
- **The row is a wrapping flex box whose parts come and go** (`_partials/app_row.html`, `.app-row` in `dashboard.css`): Stopped has two buttons, busy has one, Running has three, which wrap to a second line on a phone.
- **A press adds a line:** `.app-wait` ("starting…") goes from `display: none` to inline and can wrap to its own line.
- **Busy adds one or two more:** `.doing`, and `.lastline` once the build has printed something. Both go when the app settles.
- **Logs blinks while busy:** the busy row asks for itself every 5 s with no `hx-indicator`, so htmx puts `htmx-request` on the row itself, and `.app-row.htmx-request .app-acts > button` hides its buttons until the answer comes. `test_a_busy_row_says_what_it_is_doing_with_elapsed_and_no_run_stop` reads the missing attribute as "its own refresh hides no button", which is the wrong way round.
- **The Logs box grows as it fills:** `.tail pre` has a `max-height` of 12 lines and no height. Run opens it (F352), so the build's first lines push the page down in steps.
- **The row also grows sideways (2026-12-25, the owner saw it in the mock-up):** `.proj .plate` is a grid with no column set and `.app-row` keeps its automatic minimum width, so the uncut `.lastline` (`white-space: nowrap`) makes the row as wide as the whole build line, past the plate's edge; its ellipsis never gets to cut anything. The Archived bay's `.crate` is a grid too. The mock-up copied this into Today and its Proposed had the same fault in `.app-status`; Proposed is fixed. `test_the_projects_page_lays_out_at_phone_and_display_sizes` misses it: its page has no busy app.
- **Ruled out:** `projects.js`'s 10 s redraw of the list runs only after a new order is sent. The version notice at the top is F38's, The new-version notice becomes a tag on the top bar. Pause and Archive add their own "on its way" line on a press; that isn't Docker and stays.
- **Seen beside it:** in the Archived bay, "Its app is running: stop it first, then Forget" and the switched-off Forget are outside the swapped row, so they stay after Stop until the page is reloaded. Not part of this card.

## Decisions
- **D1. Three fixed places for the buttons**, in a new `.app-keys` grid: first Open or Run, then Stop, then Logs. The first is Open under today's condition for it, else Run; Run is on only when the app is neither busy nor up, Stop only when it is up and not busy. A button that is off is `disabled` with no `hx-post` (the look is F364's `.btn:disabled`), so a busy app still can't be pressed twice (F284 D5).
- **D2. One status line, always there,** `.app-status`: one line, cut with an ellipsis, empty when there is nothing to say. Busy: the doing words, the time, main's commit or "the old app still answers", then the build's last line. Starting with its command over (not busy, the container not healthy yet): the detail `stacks.state` gives, which is an `.app-detail` line of its own today. A press shows "starting…" or "stopping…" in that same line.
- **D3. Two layouts, each of one height.** Under 760 px wide: the state, the status line, then the first button across and Stop and Logs side by side under it. From 760 px: everything on one line, with fixed button widths.
- **D4. The pressed look is for a press only:** the rules on `.htmx-request` skip a `.busy` row, so its own refresh changes nothing on screen.
- **D5. What is new to read may add lines:** a crash or a failed update keeps its full reason and its fix button (or the work order), on lines of their own under the row; so does a press that failed. A row without Docker stays as it is.
- **D6. The Logs box has a height, not a maximum.** Opening it still moves the page once: Run opens it because the owner asked for that (F352).
- **D7. The row never passes its plate's edge:** `.app-row` gets `min-width: 0`, one rule for the list and the Archived bay; a part inside it that still pushes gets the same. A long project name beside Pause still widened the plate's column, and the row with it: the column is now held to the plate's width, and Pause drops under a name too long to share its line (the review, 2027-01-02).
- **Open question (2026-12-25): should Run still open the box?** The owner saw the mock-up grow and asked whether the real page will. It will, once, by the box (about 260 px by its CSS: 12 lines, padding and its bar), and again on a crash. The lead recommends that Run leaves it closed, since D2's status line says what it is doing and for how long. Once cut, that line has room for about 30 characters on a phone, so the build's last line shows on a desktop only; the lead's earlier answer said otherwise. The plan keeps F352 until the owner answers. If they agree: a new ticket removes `data-opens-tail` from Run and its branch in `projects.js`, turns F352's test round, and f422-01's Context and "How to test" lose their mention of it.
- **Builds on** F284's busy row and F364's switched-off button. **Makes removable** `.doing` and `.lastline` and their styles, which f422-01 removes. No new route, setting or script.
- **Cost:** on a phone, a stopped app's row is about one button line taller than today, the price of one height for every state.

## Tickets
- f422-01-the-app-row-keeps-its-height (lead: difficulty 4, where the local model's first attempts pass 16% of the time): D1 to D5, D7
- f422-02-the-logs-box-keeps-its-height (developer): D6

## Mock-up
`.softfield/cards/f422-mockup/app-row-steady.html` (Today / Proposed, stepping through a Run and a Stop at phone and desktop width; the row and the Logs box measured apart; a switch shows Proposed with Run leaving the box closed; not opened in a browser by the lead).

## Before and after
- `/projects`
