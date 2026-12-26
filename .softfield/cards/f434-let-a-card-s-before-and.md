# Milestone F434: Before and after pictures can make a tap first: a switch on, a fold open

> **State:** done · **Area:** factory · **Origin:** review · **From:** F380 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f434-let-a-card-s-before-and-start`. Report: [`.softfield/reviews/f434-let-a-card-s-before-and.md`](../reviews/f434-let-a-card-s-before-and.md).
> Planted by the owner on 2026-12-25.

## Notes
Let a card's before and after pictures include a tap first (this switch on, this fold open), so a review sees the state the mock-up draws and not only the page as it opens. From F380's review.

## Expected outcome
A card's plan can ask for a page in a state: "open Planning, tap Build, then Fast lane". The runner makes those taps before each picture, the review compares that state with the mock-up, and the card's page says which taps each picture shows.

## Done when
- A card listing `/planning` with taps on "Build", then "Fast lane" gets after pictures of the Plant box with both on, on a phone and a wide screen.
- A control the old code didn't have: the before shows the page without that tap and says so.
- A control the new code doesn't have: the after counts as failed, with the words that weren't found, and the review is told.
- No tap can change anything: a tapped button that sends something is refused, as every POST is today.
- A card that lists plain addresses gets the pictures it gets today.

## How to test
1. At this card's sign-off, open its page: under "Before and after", the Planning plate names the two taps, and After shows Build chosen and Fast lane on.
2. Flip to Before: with F380 already on main at this card's start, it shows the same state. That is expected, since this card changes no part of Planning.

## Decisions
- **D1. How a tap is written.** In `## Before and after`, after the address on the same bullet:

  ```
  - `/planning`
  - `/planning`, tap "Build", then "Fast lane"
  ```

  The words are those on the control, as the mock-up shows them, never a CSS selector: the planner writes the list before the code exists, and the owner can read it. A bullet without `, tap "…"` is a plain address, whatever follows it, as today.
- **D2. One list of entries.** `shots.pages` keeps returning a list of strings: a plain address as today, or the entry in the normal form above without backticks (`/planning, tap "Build", then "Fast lane"`). `shots.json` stores the same strings under `pages`, and the pictures keep their numbers and names. So every comparison of the list (`_take`, f85-07, f85-08) sees a changed tap with no change of its own. One function, `shots.steps(entry) -> tuple[str, list[str]]`, splits an entry into its address and its taps; the browser and the dashboard both call it.
- **D3. What a tap finds.** The first visible control (button, fold's summary, label, checkbox, radio, tab or switch) whose text or accessible name is the words, ignoring case and spacing; failing that, the first whose text starts with them (a fold's summary often ends with a count). Links are not tapped: another page is another address. The page settles after each tap as it does after loading.
- **D4. When a tap isn't found.** Before: the taps stop there, the picture is taken, and it is recorded `taken` with a reason (`nothing says "Fast lane" to tap: pictured without it`). After: recorded `failed`, with the words not found. A tap that leaves the page's path is `failed` on both. `_kept_before` keeps the reason from round to round; today it drops it.
- **D5. Safety is unchanged.** The browser still sends only GETs to the app being pictured, on the throwaway data (ADR 40 items 3 and 4). A tap on Send or Approve sends nothing. No job gets a browser (ADR 28): the runner taps what the list says.
- **D6. The review.** Its line names the after pictures that failed, with the reason. `REVIEW` says what to do with a tap that wasn't found: correct the words in the card's list when the page is right, or report a finding when the control is missing. `PLANNER` and `runner/instructions/lead.md` say when to list taps: when the mock-up draws a state the page doesn't open in.
- **D7. The card's page.** The plate shows the whole entry, its link opens the address, and a before taken without a tap shows its reason in one small line under the picture. Words in lines the panel already has: no mock-up.
- **D8. ADR 40** gets an amendment to item 5 (on this branch).
- **Builds on:** `runner/shots.py` (F85), its request guard and its list file. **Makes removable:** nothing.

## What I found (2026-12-25)
- `_browse` in `runner/shots.py` loads each address, waits for it to settle and takes the picture; nothing is ever tapped. `_PAGE_RE` ignores what follows the address, so a list with taps is harmless to the code on main now: it pictures the page as it opens.
- F380's review said it: "none shows it switched on". The review measured the lane's drawing by other means and fixed it.
- `_kept_before` rebuilds each kept before as `Picture(state)`, so a reason on a taken picture would be lost in round 2.
- `review_pictures` in `runner/milestone.py` lists taken afters only; a failed one is silent there.
- `_shot_href` in `factory_dashboard/card.py` refuses an address with a space or a quote, so an entry with taps would show with no link until f434-03.
- In the Plant box, "Build" and "Fast lane" are plain buttons (`factory_dashboard/templates/planning.html`); Fast lane's text can be followed by a small note, hence "starts with" in D3.
- Neighbours, not repeats: F260 (Before pictures on the data kept from just before the card's first merge) and F85 (Real before and after pictures of the changed pages when you sign a card off) have ready tickets in the same files. No dependency either way. With f85-07 on main, a review that corrects a tap's words gets new pictures right after its round; without it, at the next round.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | f434-01-tap-before-a-picture | lead | 5 | – | D1–D5: read the taps, make them, record what wasn't found |
| 02 | f434-02-review-and-planner-know-taps | lead | 3 | 01 | D6: the review's line, and the words of the two briefs and lead.md |
| 03 | f434-03-card-page-names-the-taps | developer | 3 | 01 | D7: the entry, its link and the reason on the card's page |

01 and 02 are the lead's: `runner/` is protected.

## Before and after
- `/planning`, tap "Build", then "Fast lane"
