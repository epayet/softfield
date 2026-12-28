---
id: f440-23-fix-project-page-plates
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
- factory_dashboard/projects_page.py
tests:
- tests/factory_dashboard/test_projects.py
finding: f440-let-s-find-opportunities-to-reduce-C4965-3
---

### Goal
Fix a checkpoint finding on f440-09-project-page-plates: Milestone summaries do not handle milestone keys that short_key cannot identify

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-09-project-page-plates.md`. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4965-3, should-fix: in `factory_dashboard/projects_page.py`, line 52.

### Finding
f440-let-s-find-opportunities-to-reduce-C4965-3: Milestone summaries do not handle milestone keys that short_key cannot identify
> milestone_summaries calls short_key(r["key"]) directly. The ticket's Context explicitly says short_key raises TaskError for a key that isn't a card, “which then prints as it is.” A valid project milestone outside the card-key format would crash project rendering instead of falling back to the original key, unlike milestones.py's established _short fallback.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1097
gate_failures: []
tokens: 1270448
```
