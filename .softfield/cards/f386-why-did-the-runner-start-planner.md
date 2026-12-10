# Milestone F386: Why did the runner start planner jobs (F180 at 12:20, then…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
Why did the runner start planner jobs (F180 at 12:20, then F382 and F380) on 2026-12-10 while fast-lane tickets were waiting? The fast lane should go before everything. If the factory was paused, the pause held the lane but not the planner (bug-66 fixes that); if it wasn't paused, find out what held the lane, and show the reason in the queue's row for that pick.
