---
id: f333-03-fix-star-on-the-desk
milestone: f333-i-would-like-to-star-or
area: factory
difficulty: 4
depends_on: []
files:
- factory_dashboard/planning.py
tests:
- tests/factory_dashboard/test_planning.py
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_queue.py
finding: f333-i-would-like-to-star-or-P3855-1
---

### Goal
Fix a checkpoint finding on f333-02-star-on-the-desk-and-thread: Open star requests do not affect desk grouping immediately

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f333-02-star-on-the-desk-and-thread.md`. What it found is under Finding:
- f333-i-would-like-to-star-or-P3855-1, blocking: in `factory_dashboard/planning.py`, line 849.

### Finding
f333-i-would-like-to-star-or-P3855-1: Open star requests do not affect desk grouping immediately
> `_with_starred` leaves `starred` equal to the stored value and only stores the pending value in `asked_star`. `_desk` then uses `starred_items` and `rest_items` from `starred`, and the template uses `item.starred` for the rose row and stamp. Thus an open `on` request is dashed but not moved to the starred partition, and an open `off` is still shown as a starred rose row. This breaks the card D3 rule that “the effective star is the newest open `star` request's value, else the stored one” and ticket f333-02 Done when: pressing star must show the new state and starred grouping at once.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 673
gate_failures: []
tokens: 688907
```
