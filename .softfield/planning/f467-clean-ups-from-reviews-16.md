# F467: Clean-ups from reviews: Milestones order, theme colours, top bar status

The planning thread behind F467's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 22:21

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-27 22:27

> The three clean-ups are planned as three developer tickets, and nothing changes on a page. The pre-flight check passes for all three; the only two problems it reports are in older F9 drafts, not this card's.
>
> 1. **The Milestones page's order is worked out in one step**: The page sorts its cards into three groups: in progress, not started, done. The code lists the keys per group, then goes through every row again for each group. One function will give each row its group and its place, and the rows are sorted once. The order you see stays the same.
>    Action: A developer ticket that keeps the behaviour. It adds one test for a case nothing covers: a card that says "in progress" but has had no job yet, which is listed with the not started.
> 2. **The theme colour clean-up covers three more copies**: The review named six test files, where I found eight copies. Three other test files hold one more each, and one of those is word for word the shared function it already imports. Leaving them would mean another clean-up card later. Two longer scripts that also compare colours stay, because splitting them saves no lines.
>    Action: One developer ticket for all eleven copies, changing tests only.
> 3. **The top bar's status is read by one test helper**: The two copies differ by one check: that the button shows ⏸ or ▶ as its name says. The stricter copy is kept and shared, so the Overview's tests now make that check too.
>    Action: A developer ticket, changing tests only.
>
> Proposals:
> - F467 plan: 3 clean-up tickets (plan)
