# Milestone F345: Why a checkpoint runs on Opus one time and Sonnet the next

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f345-why-is-sometimes-the-checkpoint-done-start`. Report: [`.softfield/reviews/f345-why-is-sometimes-the-checkpoint-done.md`](../reviews/f345-why-is-sometimes-the-checkpoint-done.md).
> Planted by the owner on 2026-12-03.

## Notes
why is sometimes the checkpoint done by opus and sometimes sonnet? [16:20:58] ── m18-what-stable-price-check-apis-could checkpoint · lead ──
[16:20:58] Review the last merges: m18-13-stay-section-redraws-whole, m18-14-stay-rows-moves-and-area-links
[16:20:58] ▶ [claude-opus] checkpoint
[16:21:47] ■ [claude-opus] checkpoint done · 1 min · $0.53
[16:21:47]   ↳ [claude-opus] m18-13 is sound: the page, Check again, Pick and the poll all render one `_stay_section`, and the tests use two areas, repeat each action and read inside the area. -- [17:09:09] ── m18-what-stable-price-check-apis-could checkpoint · lead ──
[17:09:09] Review the last merges: m18-15-stay-moves-as-asked, m18-08-flight-card
[17:09:09] ▶ [claude-sonnet] checkpoint
[17:10:08] ■ [claude-sonnet] checkpoint done · 1 min · $0.41
[17:10:08]   ↳ [claude-sonnet] Checkpoint 12 (m18-15, m18-08), from reading the diffs and code; no tests run. Not sound: the area's and the flight card's moves draw two arrows, with no colour and no "same", and the tests pass on it.

## What we know
- ADR 15 item 9: a checkpoint goes to the first agent `[roles] checkpoint` lists whose model differs from every author of the merges it reviews (`runner/router.py`, `_reviewer`). Sonnet is listed first, Opus second.
- Since ADR 58, attempt 3 of a developer ticket is Sonnet's. When a batch holds a merge Sonnet wrote, Sonnet may not review it, so Opus does.
- The jobs table shows it (`jobs.routing_reason`): 16:20 (job 3148) reviewed merges by claude-sonnet and local Qwen, so Opus; 17:09 (job 3151) only local Qwen's, so Sonnet. The last 9 checkpoints follow the rule every time.
- Cost: Opus checkpoints ran $0.53–1.13, Sonnet's $0.13–0.43.

## Decisions
- D1: the rule stays. The checkpoint's start line in the log says why its agent was picked (f345-01); the reason is already stored, only the line lacks it.
