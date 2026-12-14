---
id: f180-21-read-it-formatted
milestone: f180-how-does-one-mould-their-taste
difficulty: 3
depends_on: []
files:
  - factory_dashboard/memory.py
  - factory_dashboard/templates/memory.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
On the Memory page, Read it shows each file formatted (headings, quotes, lists, bold, code, links) with Formatted and Raw tabs, Formatted first. The owner's own files say they can be edited by hand.

### Context
The picture is the Your preferences part in the Proposed of `.softfield/cards/f180-mockup/suggestion-actions.html`. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D17 and D19.
- Today `text_html` in `factory_dashboard/memory.py` gives the raw text, escaped, with the `## Remembered` section in a `rem` span and its "from F290's review" links (f180-10). Raw keeps exactly that.
- Formatted is a new function beside it. It turns `#` to `####` lines into headings and `> ` lines into a quote, and gives every other run of lines to `_to_html` in `factory_dashboard/milestones.py`, which already does lists, bold, code and links, and escapes the rest. Keep the Remembered section in the `--memory` colour with its links. Don't change `_to_html`: the review sheets use it. Add no library.
- The tabs switch with a class and CSS, as the switch in `factory_dashboard/static/deck.js` does: no reload, no request. The summary reads "Read it · as it is now".
- Under each file that is the owner's own (`whose` says so), add one line: "This file is yours: change it in any editor (<its path>). The next job reads it as it is."
- Change the page's opening line (`mem-lede`): "What every job is told, as it is now: yours, Softfield's, and this project's. Your own files you can edit by hand; for the rest, say so on any card's thread, or press a suggestion's verb below."

### Done when
- Read it opens on Formatted: owner.md's `# The owner…` is a heading, its `>` label a quote, its bullets a list, and `**Asked only for:**` bold; Raw shows the text as typed
- a `<script>` in a file's text shows as text in both tabs
- the Remembered section keeps its colour and its card links in both tabs
- your own files carry the "This file is yours" line; the shipped ones and a project's don't
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: all-tests)
attempts: 3
tokens: 6716110
logs: .softfield/var/runs/20261211-010851/f180-21-read-it-formatted
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
