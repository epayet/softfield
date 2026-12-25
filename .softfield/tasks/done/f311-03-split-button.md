---
id: f311-03-split-button
milestone: f311-i-can-t-really-comment-on
difficulty: 3
depends_on:
  - f311-02-split-request
files:
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/requests.py
  - factory_dashboard/coming.py
tests:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_requests.py
area: factory
---

## Goal
Every merge shows a "Not a repeat: split it back" button on both cards' pages, which shows as on its way the moment it is pressed.

## Context
- The picture to build: `.softfield/cards/f311-mockup/split-back.html` (Proposed).
- Read `.softfield/cards/f311-i-can-t-really-comment-on.md`, D3 and D4.
- `factory_dashboard/templates/thread.html`: the merged-away page draws `#merged-on` (one `.merged-on-card` per merge); the kept page draws a `.merged-here` link per merge in the card head. The merged-away page has no `#reply` (`merged_on|length != 1`), yet its points still draw `comment-box`.
- The examples to follow: the Remove seed button (`drop_seed`, its post and its test in `tests/factory_dashboard/test_thread.py`) and Sign off (the button replaced by the dashed `#signing-off` pill from a `<template>` before the request).
- `runner/requests.py` defines `SPLIT` (f311-02); `factory_dashboard/requests.py` lists the kinds the page may post; `factory_dashboard/coming.py` lists waiting requests that show as on their way (`drop_seed` is there).
- `factory_dashboard/templates/proposal.html` has the line "Done: the lead merged them. To undo it, say so on the kept card's thread."

## Done when
- On a merged-away card's page, each `.merged-on-card` has a `btn plain` "Not a repeat: split it back" with the aside "Brings F307 back as its own card, at the runner's next pick" (the card's own key); it posts `{"kind": "split", "subject": "<the merged-away card's key>"}`.
- On the kept card's page, each "Merged here" line has the same button beside it, posting the merged card's key.
- Pressing either replaces it at once with a dashed pill "Splitting back at the runner's next pick"; after a reload, while the request waits, the pill shows instead of the button.
- On a merged-away card's page, the points have no "Comment…" boxes.
- `proposal.html`'s merged line reads "Done: the lead merged them. Not a repeat? Split it back from either card's page."
- Both look as in the mock-up on a phone (390 px) and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
