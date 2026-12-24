---
id: f402-01-memory-sources-link
milestone: f402-each-kept-memory-line-could-show
difficulty: 3
agent: lead
depends_on: []
files:
  - runner/memory.py
  - factory_dashboard/memory.py
  - factory_dashboard/card.py
  - factory_dashboard/templates/_partials/memory_line.html
tests:
  - tests/runner/test_memory.py
  - tests/factory_dashboard/test_memory.py
area: factory
---

## Goal
Every "from …" on the Memory page that names a review, a planning thread or a weekly report is a link to it, in the project it came from, both in the kept lines (Formatted and Raw) and on the waiting suggestions' plates.

## Context
- Plan and decisions D1 to D3: `.softfield/cards/f402-each-kept-memory-line-could-show.md`.
- A kept line ends `(owner, <date>, from <words>)`, the words from `source_words` in `runner/memory.py`: "F290's review", "F388's thread", "the report of 2026-11-23", "the backfill". Kept lines from other projects' threads exist (`m18`, `m45`, both travel-companion's).
- Today only "from X's review" links: `_FROM_REVIEW` and `_card_href` in `factory_dashboard/memory.py`, used twice (`_remembered_line` for Raw, `_remembered_blocks` for Formatted). `_card_href` prefers the page's project, then the oldest card with the key.
- A waiting plate says `from {{ words }}` in `factory_dashboard/templates/_partials/memory_line.html`, drawn by `memory_plate` in `factory_dashboard/card.py`; its `Suggestion.source` for a thread is `<card>/m<message id>`, and `planner_messages.thread_id` → `planner_threads.project_id` gives its project.
- Pages: a card `/milestones/<full key>?project=<name>`, a thread `/planning/<short key>?project=<name>` (`factory_dashboard/thread.py`), a week `/reports/<monday>` (`factory_dashboard/reports.py`; a report source's day is its file's stem in `.softfield/reports/`).
- `source_words("general/m12")` returns "GENERAL/M12's review" today, because `_THREAD_RE` wants a card key.
- Project rule (`.softfield/project.md`, Remembered): a milestone key is unique per project only; every lookup by key carries its project.
- Tests build their own database and files in a temporary folder; none reads the live owner.md or project.md.

## Done when
- `source_words` gives "the general thread" for `general/m<n>`; the other words are unchanged.
- One function in `factory_dashboard/card.py` turns a line's "from <words>" into a link: a review → its card page, a thread → its thread page, the general thread → the factory project's `/planning/general`, a report → `/reports/<day>`; "the backfill", or anything it can't resolve, stays plain escaped text. Raw, Formatted and the plate all call it; `_FROM_REVIEW`'s and `_card_href`'s copies in `factory_dashboard/memory.py` are gone.
- The project: a line in a project's project.md links into that project; a line in the owner's own files links to the one project that has that card or thread, and to none when two or more do. A plate's thread source takes its project from its message id. A test with the same key in two projects shows no link for an owner.md line and the right one for each project.md line.
- Tests show each kind linked in Raw and Formatted, a plate's "from F388's thread" linked to the thread's project, and "the backfill" unlinked.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
