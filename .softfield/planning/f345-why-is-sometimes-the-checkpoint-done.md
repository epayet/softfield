# F345: Why a checkpoint runs on Opus one time and Sonnet the next

The planning thread behind F345's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 00:04

> why is sometimes the checkpoint done by opus and sometimes sonnet? [16:20:58] ── m18-what-stable-price-check-apis-could checkpoint · lead ──
> [16:20:58] Review the last merges: m18-13-stay-section-redraws-whole, m18-14-stay-rows-moves-and-area-links
> [16:20:58] ▶ [claude-opus] checkpoint
> [16:21:47] ■ [claude-opus] checkpoint done · 1 min · $0.53
> [16:21:47]   ↳ [claude-opus] m18-13 is sound: the page, Check again, Pick and the poll all render one `_stay_section`, and the tests use two areas, repeat each action and read inside the area. -- [17:09:09] ── m18-what-stable-price-check-apis-could checkpoint · lead ──
> [17:09:09] Review the last merges: m18-15-stay-moves-as-asked, m18-08-flight-card
> [17:09:09] ▶ [claude-sonnet] checkpoint
> [17:10:08] ■ [claude-sonnet] checkpoint done · 1 min · $0.41
> [17:10:08]   ↳ [claude-sonnet] Checkpoint 12 (m18-15, m18-08), from reading the diffs and code; no tests run. Not sound: the area's and the flight card's moves draw two arrows, with no colour and no "same", and the tests pass on it.

## The lead, 2026-12-03 07:54

> Each checkpoint goes to a model that didn't write any of the code it reviews, which is why it switches between Opus and Sonnet. I've drafted one small ticket so the log line says why each model was picked.
>
> 1. **Why it switches**: This is the rule from ADR 15 item 9: a checkpoint never reviews its own model's work. It goes to the first agent listed for checkpoints whose model wrote none of the merges it reviews. Sonnet is listed first, then Opus. Since ADR 58, Sonnet takes the third attempt on a developer ticket. So when Sonnet wrote one of the merges, Sonnet can't review that batch and Opus does. The database shows this for your two runs. At 16:20 (job 3148) the merges were by Sonnet and the local Qwen, so Opus reviewed. At 17:09 (job 3151) they were by local Qwen only, so Sonnet reviewed. The last 9 checkpoints all followed this rule.
>    Action: Nothing to fix in the routing; it works as designed.
> 2. **What it costs**: Opus checkpoints cost $0.53–1.13 each, Sonnet's $0.13–0.43. The extra cost only comes when Sonnet rescued a ticket on its third attempt, and that is exactly when a second model's review matters most. I'd keep the rule rather than let Sonnet review its own work to save about 40 cents.
>    Action: Keep ADR 15 item 9 as it is.
> 3. **Let the log say why**: The reason is already saved for every job, but the log line shows only `▶ [claude-sonnet] checkpoint`, so you had to ask. f345-01 adds the reason to the end of that line, for example `· reviews merges by local-qwen…, so another model`. It is one lead ticket of difficulty 1, and only checkpoint lines change. This card only changes a log line, so there is no mock-up.
>    Action: Ticket f345-01, a lead ticket (the runner's code is protected).
>
> Proposals:
> - F345: a checkpoint's log line says why it got its model (plan)
