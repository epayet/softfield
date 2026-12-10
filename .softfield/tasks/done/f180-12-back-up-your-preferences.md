---
id: f180-12-back-up-your-preferences
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
agent: lead
files:
  - runner/backup.py
  - tests/runner/test_backup.py
tests:
  - tests/runner/test_backup.py
---

### Goal
The daily backup also keeps copies of the owner's own preference files from the machine folder (owner.md, engineering.md and known-range.md), beside the metrics database's.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` item 9. Write the tests first: `runner/` is protected.
- `runner/backup.py` copies the database (`copy`) and keeps a number of copies (`prune`). Follow its naming: a stamped name per file (`owner-<stamp>.md`) written under a temporary name and then renamed. `prune` keeps the same count for each kind, and must never count or remove another kind's files.
- The machine folder is where `config.author_override` in `runner/config.py` points. A file that doesn't exist is skipped without an error.

### Done when
- with the three files in the machine folder, a backup leaves a stamped copy of each beside the database's
- with neither, the backup does what it does today and raises nothing
- pruning keeps the configured number of copies of each kind, and never removes another kind's
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
