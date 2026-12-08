---
id: f358-01-every-request-on-its-way
milestone: f358-the-queue-page-has-a-couple
difficulty: 3
depends_on: []
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
tests:
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
`queue.pending(conn)` returns every owner request the runner hasn't applied yet, from every project, each with what it is in the owner's words, what the next pick makes of it, whether it will start work, and where it lives.

## Context
- Read `.softfield/cards/f358-the-queue-page-has-a-couple.md`, D1 to D3: D2's table gives each kind's words, its `joins` and its link.
- Today: `ORDER_KINDS`, `Pending` and `pending` in `factory_dashboard/queue.py`. They keep only eight kinds. Replace `ORDER_KINDS` with the `WAY` table and give `Pending` D2's fields. Keep the name `pending(conn)`, because f358-02 renders it.
- The example to follow: `coming` in `factory_dashboard/coming.py`. It reads a plant's words with `owners_words` (`runner/requests.py`) and marks a change on the plant it edits with `open_changes` and `CANCELLING` (`factory_dashboard/overview.py`). `_card_titles` there reads a card's title.
- The request kinds and what their subject and value hold: the constants at the top of `runner/requests.py`. A plant's `ask` and `build` are in its value's JSON.
- The template keeps today's strip until f358-02 replaces it. In this ticket, only change the strip's loop in `factory_dashboard/templates/queue.html` to show `p.what` and `p.becomes` in place of `p.words` and `p.subject`, so the page still renders.

## Done when
- With open requests of each kind in D2's table, `pending` returns one `Pending` per request, oldest first, with the table's `what`, `becomes`, `joins` and `link`; a card's key is upper case and its title follows.
- A `change` makes no row of its own: the plant or message it changes says `change="changed"`, or `"cancelling"` for `{cancel: true}`; a change whose target is gone shows nothing.
- `dismiss` and `priority` requests make no row; a kind missing from `WAY` shows its kind name with "at the next pick".
- A test checks that every request kind constant in `runner/requests.py` (except `dismiss` and the retired `priority`) has a row in `WAY`.
- Done or dismissed requests never show.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 3226
gate_failures: ['ruff']
tokens: 8941341
```
