# Milestone F417: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-23.

## Notes
- Simpler: in `runner/loop.py`, `work_queue` takes three switches for which part of the line to run (`take_tickets`, `lane_only`, `starred_only`); make them one argument that names the part, about 10 lines less. From F414's review.
