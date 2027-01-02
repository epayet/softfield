# Review: F427, softfield look page starts a long page from a heading or a position

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
A review or a planner can now read any part of a long dashboard page, from some words, a position or a section.
It matches its plan, checked on the live Memory page; it had no mock-up.

### 1. What changed
- `softfield look page /memory --from "For people"` starts at the line with those words, so the lead can reach the README at the bottom of the Memory page. That page is 323,606 characters today, and a look stops at 40,000.
- A section in the address works: `/memory#part-project` starts at the project's own part. Before, the part after `#` was dropped without a word and the page came from its top.
- A page that is cut now says how to go on, such as `go on with --from 40000`.
- Words, a section or a position that isn't on the page is refused in one plain line.

### 2. How to test it yourself
1. On any Softfield card's thread, ask the lead: "What does the README at the bottom of the Memory page say under Licence?" It should answer from the page ("MIT: see LICENSE").
2. Or in a terminal, in Softfield's folder, run `softfield look page /memory --from "For people"`: it starts at "For people", just above the README.
3. Run `softfield look page /memory#nowhere`: it says "no section #nowhere on that page" and prints nothing else.

### 3. Done when, as of now
- **Met:** a look at the whole Memory page ends by naming the next `--from`, and its last part ends with the page's last character (both read live). The tests follow every step from first to last and get the whole text back.
- **Met:** `--from "Known range"` starts at that heading on the live Memory page.
- **Met:** `/memory#part-project` starts at the project's own part on the live page, and a section that isn't there is refused.

### 5. Decisions made along the way
- **A position at or past the end of the page is refused, and the line says how long the page is.** The plan only said this for a missing section. The other option was to print nothing, which looks like an empty page. *The lead, in f427-01-look-page-from.*

### 6. What next
- **Factory:**
  - Builds on this card:
    > Let `softfield look page` print each link's address after its words when asked (say `--links`), so a review can check where a page's links go: F402's review couldn't, because links show as plain words (`runner/look.py`).
  - Older complexity in the files this card touched:
    > Simpler: in `tests/runner/test_look.py`, nine calls of `look.disk` spell out the same made-up folders by hand; let them use one small helper that fills those in, about 15 lines less.

### 8. How the work went
- One ticket, done by Sonnet at the first attempt in under 6 minutes. The review changed one line of one test: it asked for "the first line that begins with these words" with words only one line began with.

<!-- runner report -->
<!-- /runner report -->
