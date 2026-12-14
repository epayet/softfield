# Milestone F388: Keeping a line on the Memory page can never make main fail its tests

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  Keeping backfill lines on the Memory page made main red for two hours (2026-12-10, 10:18), because two tests in tests/runner/test_memory.py read the live instruction files, and nothing on the desk said main was red. A memory commit should run the tests it can break before it lands, and a red main should show on Needs you at once. -- i'm not sure it should run tests every memory change, that sounds slow but it shouldn't break main for sure
