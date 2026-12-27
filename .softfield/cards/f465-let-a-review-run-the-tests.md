# Milestone F465: A review runs the tests in parallel, as every other check does

> **State:** idea · **Origin:** review · **From:** F453 · **Edited:** yes
> Planted by the owner on 2026-12-27.

## Notes
Let a review run the tests in parallel: its brief gives a plain `uv run pytest`, which wasn't done after 10 minutes on F453, while the same tests with `-n 6` took 2 min 12 s (`check_line` in `runner/prompts.py`). -- I thought we had parallels tests already? Otherwise yes of course. Are tests slow again?
