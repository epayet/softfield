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
- Memory: the two `class="mine"` lines in `factory_dashboard/templates/memory.html`, "Saved on…" and "This file is yours…", are drawn under every file. Read their tests first: they check which files are whose.
- `.q-head` and `.h-head` go from `factory_dashboard/static/dashboard.css` with their markup.

### Done when
- both plates keep the page's note ("worked out at 10:44, the runner's last pick · refreshes every 30 s"; "newest first"), and the Queue's 30-second refresh still updates its counts
- an opened queue row shows only what the row doesn't: why it is early, its pre-flight, its links and its button; a row's reason still shows once
- History explains the pace post once, at the foot, only when a pick on the page has one
- Memory says once per part that the files are yours, or where a change is saved; each of your files still shows its path, and the README still says when it reaches GitHub
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
