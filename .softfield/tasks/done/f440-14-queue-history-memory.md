---
id: f440-14-queue-history-memory
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
agent: lead
depends_on: [f440-02-page-plate-on-runs]
files:
  - factory_dashboard/templates/queue.html
  - factory_dashboard/templates/history.html
  - factory_dashboard/templates/memory.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
  - tests/factory_dashboard/test_history.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
Queue, History and Memory say each explanation once, and Queue and History open with the page plate.

### Context
The picture to build is Proposed under "/queue, /history, /memory and the top bar" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1 and D4 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- Queue: `macro row` in `factory_dashboard/templates/queue.html` prints the goal, the reason and the wait on the row, then again in its `dl`. The three counts in `#q-readouts` move into the plate; the counts by project stay where they are.
- History: the `k-pace` line in `factory_dashboard/templates/history.html` is drawn inside every pick's fold. The `k-mark` line says what was kept back at that pick, so it stays.
- Memory: in `factory_dashboard/templates/memory.html`, the line "This file is yours: press Edit…" goes altogether (D11): the file's name is its path, its facts say "yours", and the Edit button is beside it. The "Saved on…" line is drawn under each of the project's files: once is enough. In `tests/factory_dashboard/test_memory.py`, `_mine` finds the owner's files by the line that goes: it now reads the `whose` span, so the test still checks which files are whose.
- `.q-head` and `.h-head` go from `factory_dashboard/static/dashboard.css` with their markup.

### Done when
- both plates keep the page's note ("worked out at 10:44, the runner's last pick · refreshes every 30 s"; "newest first"), and the Queue's 30-second refresh still updates its counts
- an opened queue row shows only what the row doesn't: why it is early, its pre-flight, its links and its button; a row's reason still shows once
- History explains the pace post once, at the foot, only when a pick on the page has one
- Memory nowhere says "This file is yours" or "The next job reads it as it is", in those words or others; each of your own files still shows its path, "yours" and its Edit button
- Memory says once, under "This project", that a change is saved on the project's main; the README still says when it reaches GitHub
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
