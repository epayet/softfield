# Review: F317, a shared open_page for the dashboard's browser tests

- **Status:** done, signed off by the owner on 2026-12-02.

**Status:** round 2: the one should-fix from round 1 is fixed (f317-04); nothing left open, ready for your sign-off.

### 1. What changed
- Nothing changes on the dashboard's pages, except one small fix: on a phone, the ‹ › arrows of a thread's points now come back fully below the top bar after a scroll up, rather than under the bar while it slides back.
- The dashboard's browser tests open a page through one `open_page` in their conftest, rather than 46 copies of the same eight lines in `test_app.py`, two in `test_agents.py` and a private helper imported from `test_planning.py`: about 360 lines of test code fewer.
- When a checkpoint finds a problem in a tests-only ticket, its fix ticket is now tests-only too, so the runner no longer refuses it before a developer gets a try.

### 2. How to test it yourself
1. On your phone, open a card's thread in Planning that has a review with several points (a plan or an ADR).
2. Scroll down until the ‹ › arrows go under the top bar, then press ›.
3. The page scrolls back up and the arrows sit just below the top bar, not under it.

### 3. Done when, as of now
- **Met:** one `open_page(page, client, path, *, origin)` in `tests/factory_dashboard/conftest.py`; test_planning's `_open` is gone and the seven files that imported it use the conftest's.
- **Met:** the copies in `test_app.py` and `test_agents.py` that only serve static files and the client are gone, and `_open_at` too; the four that abort `/live`, record posts, answer 500 or count loads stay (D3).
- **Met:** `ORIGIN` and `STATIC` come from the conftest in every file F317 touched (D1); only `test_overview.py` and `test_line.py`, which the card left alone, keep their own.
- **Met:** no test's assertions changed (D4); the one test changed beyond its opening line, the phone arrows test, now waits for the bar to settle, with the bug it caught fixed in `deck.js`.

### 5. Decisions made along the way
- **A real bug in `deck.js` was fixed inside a test-only card.** The phone arrows test failed three times on f317-01, and on main too: the nav scrolled back to the top bar's moving edge mid-slide. It now measures where the bar stands when shown. *The lead, on f317-01.*
- **The runner's fix tickets follow a tests-only ticket's kind.** The checkpoint's fix for f317-02 listed only tests without `tests_only`, so pre-flight refused it before any attempt; `fix_ticket` in `runner/review_job.py` now carries `tests_only` over, with a test. *The lead, on f317-03.*

### 6. What next
- **Factory:**
  > Simpler: in tests/factory_dashboard/test_app.py the three pause and resume tests (around lines 2676–2880) each write the same route that records `/requests` and swaps a stale and a fresh `/live`; one shared helper would save about 40 lines.

  > When a ticket's Done when says something is gone from a file ("no route function that only…"), the runner should check it with a search before merging, since f317-02 passed every gate with 26 of its 46 copies still there.

  > When the local model's request fails because it is larger than its context, the runner should pass the ticket to the next agent at once rather than retry it with the same files, since f317-04's two local attempts both ended at 152k of 130k tokens after reading the 4,000-line test_app.py.

### 8. How the work went
- The local model ran f317-02 for 75 minutes on one attempt and removed about half the copies; the gates passed because none checks a Done when like "none left". The checkpoint caught it, which is what it is for.
- The checkpoint's fix ticket was refused by pre-flight because a tests-only ticket's fix wasn't marked tests-only; the runner now does that, so the next such fix reaches a developer.
- The round 1 fix (f317-04) was an easy job, but the local model never edited a file: both attempts went over its context after opening test_app.py whole. Sonnet finished it in 4 minutes for $0.17. Tickets that touch a very large file are a poor fit for the local model until it reads files in parts (see What next).

### 9. What clogged the factory line
- f317-03 waited about 14 hours (1 Dec 13:38 to 2 Dec 03:46) parked for Claude's limits after pre-flight refused it; the runner fix above stops that refusal, so this kind of fix goes to the local model next time.

<!-- runner report -->
<!-- runner report -->
