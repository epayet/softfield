# Milestone F367: When a local attempt writes under about 1 token a second…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-08.

## Notes
When a local attempt writes under about 1 token a second (f350-01 wrote 503 tokens in 20 minutes on 5 Dec, against about 15 a second today), stop it early, record "model slow" with the speed, and hold the developer tickets until the speed is back, instead of spending three attempts and an escalation on a ticket that was fine. From F350's review. -- edit: is that what really happened? Do we have metrics on token per second without looking at LM studio?
