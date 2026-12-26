# Milestone F402: A kept memory line links to the review, thread or report it came from

> **State:** done · **Area:** factory · **Origin:** review · **From:** F180 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f402-each-kept-memory-line-could-show-start`. Report: [`.softfield/reviews/f402-each-kept-memory-line-could-show.md`](../reviews/f402-each-kept-memory-line-could-show.md).
> Planted by the owner on 2026-12-17.

## Notes
Each kept memory line could show the reviews and replies that followed it, so I can see whether a preference actually changed the factory's work. From F180's review. -- i'm not so interested in that, unless there's a nice way to do it. at the very least, if it says 'from m18's planning thread' or something, there should be a link to it

## Plan (2026-12-17)
Drop the "what followed" idea; make every "from …" on the Memory page a link to where the line came from. One lead ticket (it touches `runner/memory.py`, protected), small.

### What the code does now
- A kept line is written by `memory.edit` (`runner/memory.py`) as `- <rule> (owner, <date>, from <source words>)`, the words from `source_words`: "F290's review", "F388's thread" (a planner reply, source `f388/m<message id>`), "the report of 2026-11-23", "the backfill". The message id and the project are not written.
- The Memory page links only "from F290's review", to the card page (`_FROM_REVIEW` and `_card_href` in `factory_dashboard/memory.py`, in both Raw and Formatted, twice the same code). "F388's thread" and "the report of …" are plain text. So "from M18's thread" (a travel-companion thread; kept lines from `m18` and `m45` exist) has no link.
- `_card_href` takes the page's project first, then the oldest card with the key: for a line in your owner.md, read on Softfield's Memory page, a key two projects share would link to the wrong one.
- A waiting suggestion's plate (`memory_plate`, `factory_dashboard/milestones.py`) says "from F388's thread" with no link either, though its source still has the message id.
- Bug found: `source_words("general/m12")` gives "GENERAL/M12's review", since `_THREAD_RE` wants a card key. No such line is kept yet.

### Ruled out
- **Showing the reviews and replies that followed a line:** nothing records which job read or acted on which line: every line goes into every brief. "Reviews after the line's date" would list every review since, which says nothing about the line. No honest version is cheap.
- **Writing the project or message id into the kept line:** a longer line in a file the owner reads, for a rare clash. The link finds the project from the database instead, and shows no link rather than guessing.
- **A link to the exact reply in the thread:** the lead's messages have no anchor (`thread.html`; the newest already uses its id for `latest-reply`). The thread is enough.

## Decisions
- **D1, one function turns source words into a link:** in `factory_dashboard/milestones.py` beside `memory_plate` (the Memory page already imports from there). It covers "X's review" → the card page, "X's thread" → `/planning/<key>?project=<p>`, "the general thread" → the factory project's general thread, "the report of <day>" → `/reports/<day>`. "The backfill" has no page and stays plain. Raw, Formatted and the waiting plates all call it. Builds on `_FROM_REVIEW` and `_card_href`; removes their two copies in `factory_dashboard/memory.py`.
- **D2, never a guessed project:** a line in a project's project.md links into that project; a line in your own files links to the one project that has that card (review) or thread; two or more, no link. A waiting plate's thread source finds its project exactly from the message id (`planner_messages` → `planner_threads`). This replaces "the page's project first".
- **D3, the general thread is named so:** `source_words` gives "the general thread" for `general/m<n>`.
- No mock-up: the same words on the same page become links drawn like today's review links; nothing moves or changes colour.
- **D4, a suggestion's source links on the Memory page only** (owner, 2026-12-25, at sign-off: "if I'm on the review itself there is no need to link to where I am"). This narrows D1. `memory_plate` takes `link_source`, off by default; only `waiting_plates` (the Memory page) turns it on. Elsewhere the words stay, plain. Builds on `source_link`; nothing becomes removable. No mock-up: the same words lose their link, nothing moves.

### Found for D4 (2026-12-25)
- `memory_plate` (`factory_dashboard/card.py`) has four callers: `waiting_plates` in `memory.py` (the Memory page), `_to_html` in `markup.py` (a card's review, also shown on its thread), `thread.py` (a reply) and `reports.py` (a week's read).
- The last three only draw suggestions written on that same review, thread or report, so their link always leads back to where the owner is. Hence one switch, not a comparison of addresses.
- Ruled out: dropping the words too off the Memory page. They do no harm, and the owner asked only for the link to go.

## Tickets
- `f402-01-memory-sources-link`: D1 to D3 (lead, protected). Done.
- `f402-02-plate-links-on-memory-only`: D4 (developer).
