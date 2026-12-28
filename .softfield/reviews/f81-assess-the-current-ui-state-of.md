# Review: F81, Bring the factory theme to the older pages, the Planning room first

- **Status:** reviewed on 2026-12-28 (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
The older pages and the Planning room now wear the factory look: plate headers, corner ticks, square tags, two kinds of button.
It follows the plan and the mock-up, except the floor's faint grid and the quarter marks under meters, which later cards (F215, F229) took out.

### 1. What changed
- Every panel is a plate with a striped header and corner ticks, and "Needs you" is the one yellow plate. Tags are square, and buttons are either yellow with a cut corner or outlined.
- The Planning room, a card's conversation and a proposal's page now take their look from the shared stylesheet, so a theme change reaches them too. A test stops fixed styles from creeping back in.
- On the Overview, a running job's numbers read as large readouts, the queue's count is one big number, and Next in line is a row of crates edged in the lead's or the developer's colour.
- An empty panel shows an idle crate beside its words. This review extended it from two places to every themed page. The before and after pictures are taken after this review, so I haven't compared them.

### 2. How to test it yourself
1. On your phone, open the Overview in the dark theme. Look at the plates, the readouts under Now and the crates under Next in line, then switch to the light theme and look again.
2. Do the same in the Planning room: the two tiles at the top, the Plant box and your desk, in both themes.
3. From your desk, open a conversation and then a proposal: their sections should look like the rest of the floor.
4. On the Jobs page, type a card that doesn't exist, such as `none`, and press Show: an idle crate stands beside "No jobs match".

### 3. Done when, as of now
- **Met:** the Overview, Tickets, Jobs, Runs, Agents, Bench, Planning, a conversation and a proposal draw their panels as plates with corner ticks. Tests check the drawn plates on the Overview and the Planning room, in both themes; the other pages share the same rule. The Timeline page is now History, which has its own plates.
- **Met:** an empty panel shows the idle crate (tests, on five pages).
- **Met:** the panels, tags and buttons have no rounded corner. The round status lamps stay, and so does the theme switch, which F69 drew slightly rounded.
- **Met:** the pages of the Planning room, a conversation and a proposal carry no fixed style of their own, only computed widths and positions and an item's colour (test).
- **Your check:** the Overview and the Planning room look right on your phone, in both themes.

### 5. Decisions made along the way
- **A switched-off "Send new order" button looks like every other switched-off button: grey, see-through, dashed.** The ticket asked for its old plate colour, but F364 has since given all buttons one switched-off look. The ticket for it is set aside. *The lead and the owner, on f81-13.*
- **An item's own colour may stay inside the page, beside the meters' widths and positions.** It is worked out per item, so the stylesheet can't hold it. *The lead, on f81-07.*
- **Every empty panel uses one shared piece for its crate and words.** The other option was copying the same line into about a dozen pages. *The review.*

### 6. What next
- **Factory:**
  - Two clean-ups in the files this card touched:
    > Simpler: in `factory_dashboard/static/dashboard.css`, the `.mem-file .btn` rules draw a second button set for the Memory page's files; let those buttons use the shared `.btn` rules, about 5 lines less.

    > Simpler: in `tests/factory_dashboard/test_dashboard.py`, about a dozen tests of the plates, tags, meters and buttons search the stylesheet's text, so an overridden rule still passes; replace them with a few that measure what the browser draws, about 80 lines less.
  - The wait described under section 9:
    > On the board, mark a card whose only tickets left are small lead ones, with the minutes they need, so I can move it up and finish it instead of leaving it nearly done for weeks.

### 7. Left for later
- f81-13, the switched-off button's old colour, stays set aside. It has nothing left to fix, so leave it there.

### 8. How the work went
- The two tickets that moved whole pages' styles into the stylesheet (04 and 05) were too big for the local model: all six of its attempts failed or ran out of time, and Opus finished both in 29 minutes for $5.32.
- Early tests searched the stylesheet's text instead of the page, so they passed while the crate showed nowhere and a button had lost its yellow. The checkpoints caught both. This review found the "Next in line" heading in the browser's plain style, and it now has a test that measures it.

### 9. What clogged the factory line
- Failed local attempts took about 8 hours, nearly 6 of them on tickets 04 and 05.
- The last six lead tickets were ready by 6 November and ran on 28 December, in about 20 minutes altogether. Section 6 has a suggestion for this.

<!-- runner report -->
<!-- /runner report -->
