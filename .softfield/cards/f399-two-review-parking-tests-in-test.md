# Milestone F399: Tests that fail on a busy machine: keep subprocess off the fake clock

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-17.

## Notes
Two review-parking tests in test_milestone.py fail when the machine is busy (12:01 instead of 12:00); make their clock fully fake so check-all never fails for load. -- also how to make that not happen agian?
