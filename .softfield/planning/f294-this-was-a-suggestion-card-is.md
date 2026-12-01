# F294: Sonnet takes Qwen's hard tickets and second tries, before Opus steps in

The planning thread behind F294's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-24 22:08

> This was a suggestion card, is that a model capacity issue?
> Projects-page button tickets with browser tests (f124-02, f262-02, f273-02) all escalated after hours on the local model on 24 Nov: send tickets that add an htmx button with Playwright tests to the lead, or split the browser tests into their own ticket.
>
> Is the best solution to split test and give them higher difficulty levels?
> I've been wondering how my Qwen is doing I've seen opus take over a lot. Does it currently take any ticket from any difficulty? Is there a threshold where it stops doing well? Would it actually be more efficient to use sonnet for hard tickets rather than have Qwen fail and opus take over?
> By more efficient here I'm talking about money/tokens rather than time. I don't mind slow of it can do it

## The lead, 2026-11-25 08:18

> I checked the routing code and Qwen's results since 1 November. My recommendation is to send the hard tickets and Qwen's second try to Sonnet, not to split out the browser tests. I've drafted that as ADR 54, with two tickets.
>
> 1. **Does Qwen take every difficulty? Yes**: Today only Qwen is listed as a developer, so it takes every developer ticket at every difficulty. The difficulty only chooses between cloud agents, and none is listed. That's why the reason line reads 'the floor: no cloud agent listed' (119 jobs since 15 Nov). When Qwen fails twice, Opus writes a direction. When it fails a third time, Opus takes the ticket over (an escalation). That's the 'Opus taking over' you've been seeing.
>    Action: Nothing on its own; points 4–5 change it.
> 2. **How Qwen is doing: well on most work**: Since 1 Nov Qwen started 203 developer tickets and merged 167 of them (82%). Opus finished 32 by escalation, and 4 are still open. An escalated ticket had already spent about 2 hours of Qwen over 3 attempts. Qwen is worth keeping: it does four in five tickets for free.
>    Action: Nothing.
> 3. **Where it stops doing well: difficulty 4, and tickets across 3+ files**: Merged by difficulty: 1: 20/20, 2: 51/59, 3: 61/75, 4: 19/30 (63%), 5: 10/13, 6–7: 6/6 (too few to read). The number of files touched predicts it better than difficulty does: 1 file 93%, 2 files 83%, 3 or more 74%. The three Projects-page tickets were scored 2–3 but touched 3–4 files with a template, so they were underscored.
>    Action: ADR 54 item 4: the planner gives difficulty 4 or more to a ticket touching a template plus 2+ other files (ticket f294-02).
> 4. **Sonnet first on hard tickets is cheaper, in dollars too**: Opus's help for Qwen (directions and escalations) cost $106 since 1 Nov. Per Qwen ticket that's $0.07 at difficulty 1, $0.35 at 2, $0.49 at 3, $1.17 at 4 and $0.88 at 5. Sonnet doing lead tickets in the same weeks passed 69 of 71, at $0.24 (difficulty 2), $0.43 (3) and $0.41 (4) a ticket. So at difficulty 4, Sonnet doing the ticket costs about a third of Qwen failing and Opus finishing it. At 3 they're about even. At 1–2, Qwen is the cheaper choice and should keep the work. Caveat: Sonnet's figures come from lead tickets, and as a developer it has only F1's 3/3.
>    Action: ADR 54 item 1: difficulty 4 and up goes to Sonnet first; Qwen keeps 1–3.
> 5. **The bigger saving: Qwen's second try goes to Sonnet, not to an Opus direction**: An Opus direction costs $0.67 on average, which is more than Sonnet doing a difficulty-3 ticket from scratch. And a third of the tickets that got a direction still ended in an escalation ($1.88). So when Qwen fails, the next attempt goes to Sonnet: the router's 'step up' rule, already written (ADR 15 item 7), just never used because no cloud developer is listed. Opus comes in only if Sonnet fails too. Estimate, with points 4 and 5 together: roughly half to two-thirds of the $106 a month, and about 45 fewer Qwen hours spent on attempts that fail. These are API-equivalent dollars; on your subscription they mean share of Claude's 5-hour window, where Sonnet costs about a fifth of Opus.
>    Action: ADR 54 items 2–3; ticket f294-01.
> 6. **Splitting out the browser tests wouldn't have saved those three tickets**: I disagree with the split as a rule. Only f124-02 got stuck on its browser tests. f262-02 read for 20 minutes twice and made no edit. f273-02 built the panel as a Python f-string, and HTML built that way shows as raw text. A browser-test ticket split off on its own still has to read the feature's markup, and it adds a ticket and a handover. Raising those tickets' difficulty (point 3), which sends them to Sonnet (point 4), would have covered all three.
>    Action: ADR 54 item 5 and its 'Alternatives turned down'.
> 7. **Question: let Sonnet start ahead of waiting lead work?**: Today Claude takes a developer job only when no lead work waits (ADR 16 item 2). With 141 tickets ready, lead work is nearly always waiting, so Sonnet would almost never be picked and nothing would change. I recommend (a): exempt these two cases (difficulty 4 and up, and Qwen's second try), but keep the developers' 50% cap on the 5-hour window, so lead work still has half. If Sonnet can't start, Qwen takes the attempt, as today. (b) Keep the rule as it is: the change then only works when the lead's queue is empty. (c) Exempt only the hard tickets (point 4), not Qwen's second try.
>    Action: Your choice; (a) is what ADR 54 item 3 says now.
> 8. **Threshold at 4, read again after 15 tickets**: 4 is where Qwen drops to 63%. After 15 Sonnet developer tickets, the lead compares Sonnet's pass rate and cost per ticket (counting any Opus escalation) with the $0.55 per ticket Opus spends on Qwen today, and checks the findings and the 5-hour window. Then: keep it, move the threshold to 3 or 5, or turn it off. One risk: as the lead, Sonnet draws about twice Opus's review findings (F179, Sonnet as the lead on easy tickets), so the checkpoints after its merges matter.
>    Action: ADR 54 item 7; the read is written on this card.
> 9. **The switch is two lines of the machine's config, after the code lands**: f294-01 adds the setting, which is off by default, so nothing changes when it merges. Turning it on means listing Sonnet as a developer after Qwen and setting `developer_from = 4` in the machine's config. A headless job can't write there, so I'll do it in the next terminal session, or you can. Turning it off is the same two lines.
>    Action: ADR 54 item 6; no ticket.
> 10. **Two lead tickets, no mock-up**: 01 is the router change, in protected runner code, tests first. 02 is the sizing rule in the planner's instructions. Nothing changes on a page, so there's no mock-up. Both tickets wait for ADR 54 to be accepted; that's the only problem the ticket check reports.
>    Action: Approve the ADR and the plan together.
>
> Proposals:
> - ADR 54: Sonnet takes the harder developer tickets and Qwen's second try, before Opus (adr)
> - F294: Sonnet for hard developer tickets: router setting and sizing rule (plan)

## The owner, 2026-11-25 21:07

> if we do decide to get sonnet to do some dev work instead of qwen when we know it's going to be more token cost efficient this way, if we're out of claude and there is dev work available, under the never be idle rule, the ticket shouldn't be exclusive to sonnet, the qwen should do it. we have copilot checkpointers and pre-reviews which could lead to good work when claude is out. so if we do land with some kind of lead take from difficulty 4 or something similar config, the factory may still decide to route the ticket to either sonnet or qwen depending on the circumpstences. what i'm saying is, we shouldn't tag a ticket as claude dev work, but rather as dev that any dev could take and some may be better than others depending on the siutation. still to be decided what those routing choices should be
>
> On point 4: are there many examples of qwen succeeding at attempt 2 or 3 for difficulty 4 or more though? i've seen a few succesful second attepmts so my concern is using sonnet when qwen could do it, i'm not sure about not doing the qwen second try?
> On point 7: only if we are convinced it's more efficient in tokens, for which i'm not sure yet. it also depends on the size of the project

## The lead, 2026-11-25 21:39

> Your concern holds up: Qwen recovers 11 of the 26 hard tickets it fails at first. So I've redrawn ADR 54: Qwen keeps the first two attempts on every developer ticket, and Sonnet takes only the third, in place of Opus's direction.
>
> 1. **Qwen does recover hard tickets, so it keeps them**: You were right. Of 50 tickets at difficulty 4 or more since 1 Nov, Qwen merged 24 first time and 5 more on its second try, with no help and no cost. 6 more passed on the third try after an Opus direction ($4.98), and 15 went to Opus ($44.64). At difficulty 1–3 (163 tickets): 91 first time, 24 on the second try, 25 after a direction ($14.92), 20 to Opus ($45). Sending every hard ticket to Sonnet would pay for 29 that Qwen does for free. I've dropped the difficulty threshold.
>    Action: ADR 54 rewritten; its first draft is now under 'Alternatives turned down'.
> 2. **Where the money actually goes: the third attempt**: Almost all of Opus's $110 on Qwen's tickets is spent on the 69 that reach a third attempt: a $0.67 direction each, then a $1.90 escalation for the 35 where the direction didn't help. That's $1.59 per ticket. So Sonnet replaces only that step: when Qwen fails twice, Sonnet makes the last attempt on the same branch instead of Opus writing a direction. Qwen keeps attempts 1 and 2 at every difficulty. Forecast: the 69 third attempts cost about $0.50 each with Sonnet, plus Opus on the few it fails, so roughly two-thirds of the $110 saved. It's a forecast: Sonnet starts from Qwen's failed branch, not a clean main, so it may cost more than on its lead tickets.
>    Action: ADR 54 items 2–3; ticket f294-01.
> 3. **Your point 7: it now uses no more tokens than today's direction**: Sonnet steps in only where Opus already would have: each Sonnet attempt replaces a $0.67 Opus direction (about $0.50), and it should avoid most of the $1.90 escalations after it. So it doesn't jump ahead of lead work; it stands in for lead work that was coming anyway. It still keeps the developers' 50% cap on Claude's 5-hour window. On project size: a bigger project makes Sonnet read more, but Opus's direction and escalation read more too. The read after 15 Sonnet attempts is done per project, and if Sonnet turns out dearer somewhere, one config line turns it off.
>    Action: ADR 54 items 3 and 7.
> 4. **Agreed: no ticket is Claude's; the runner decides each time**: Agreed, and the plan now works that way. A ticket only says `developer`. The runner chooses who takes each attempt from who has room at that moment. When Claude is out or over its cap, Qwen takes the last attempt as today and the line never idles (ADR 50); Copilot's checkpoints and pre-reviews still read the work. I've turned down the 'mark them `agent: lead`' idea for exactly your reason. The routing choices can grow from the read: Sonnet on the second attempt, or first on hard tickets, only if the numbers say so.
>    Action: ADR 54 items 1 and 4.
> 5. **The plan is now smaller**: No new setting and no sizing rule. 01 (lead, difficulty 4): before writing a direction, the runner asks who takes the last attempt; Sonnet goes first if Claude has room, Qwen with the direction otherwise. 02 (lead, difficulty 1): these numbers go into the record of how the models do, `known-range.md`. Turning it on means listing Sonnet before Qwen for the last attempt in the machine's config, once 01 is on main. I'll do that in a terminal session, or you can. Both tickets pass the ticket check. Their file names still say 'hard developer tickets' and 'size by spread' from the first draft (a planning job can't rename files); their content is the new plan.
>    Action: Approve ADR 54 and the plan together.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt, in place of Opus's direction (adr)
> - F294: Sonnet takes Qwen's last attempt (plan)

## The owner, 2026-11-26 00:19

> Does that mean we're replacing a direction with a sonnet take over and that should be cheaper because...?
>
> Does that mean we could remove the concept of direction entirely
>
> On point 3: I don't understand this part: The read after 15 Sonnet attempts is done per project, and if Sonnet turns out dearer somewhere, one config line turns it off.

## The lead, 2026-11-26 00:55

> I've answered why it's cheaper and agreed directions can go. The plan now removes them in two more tickets: one for the runner, one for the board.
>
> 1. **Why Sonnet taking over is cheaper: one cheap model instead of the expensive one twice**: Today, when Qwen fails twice, Opus reads the branch and writes advice ($0.67). Then Qwen tries a third time and passes 47% of the time. For the other 53%, Opus reads it all again and does the work itself ($1.90). On average that's $1.59 per ticket. With the change, Sonnet reads the same branch and does the work itself. On lead tickets, Sonnet passed 69 of 71, at $0.24–0.43 a ticket where Opus spent $1.54–2.00 at the same difficulties. So you pay Sonnet once, about $0.50, and Opus only on the few Sonnet fails. Since 1 Nov that's about $70–75 saved of $110. It's a forecast, because Sonnet would start from Qwen's failed branch rather than a clean one.
>    Action: Nothing; it's ADR 54's evidence.
> 2. **What 'per project' meant (your point 3)**: The factory runs several projects, and Sonnet reads more on a big one than on a small one. So after Sonnet has done 15 last attempts on a project, I compare its cost there with today's $1.59. Example: if on a large project Sonnet averaged $1.80, it would cost more than the advice-plus-Opus route there. That project's own settings file (`.softfield/project.toml`) would then list only Qwen for the last attempt, and Sonnet would keep the job everywhere else. One line in one project's settings, nothing else changes.
>    Action: ADR 54 items 7–8, reworded.
> 3. **Yes, directions can go entirely, and I recommend removing them**: Once Sonnet takes the last attempt, it can start whenever a direction could have: both are Claude work under the same limits. The only case left for a direction is when Claude is out, and then it parks and holds the ticket until Claude is back. So the plan removes it. When Claude is out, Qwen takes the third try at once with the test output, and the line keeps going (the never-idle rule). The cost: without advice, Qwen's third try may pass less often (a retry with only the test output passed 31%, against 47% with advice). A few more tickets would then wait for Opus's escalation, much as they wait for a parked direction today. It removes about 140 lines of runner and dashboard code. Past direction jobs stay in the history pages.
>    Action: ADR 54 items 3–5; tickets f294-03 (runner, lead) and f294-04 (board, developer).
> 4. **F263, Show the lead's direction on the Overview, would show advice that no longer exists**: F263's three tickets are 4th to 6th in the queue, so they'll likely run before this plan is approved. They store each direction in the database and draw it on the Overview, for a job that ADR 54 removes. I recommend setting F263 aside: a Sonnet last attempt shows on the Overview like any other attempt. If F263's tickets run first anyway, f294-03 leaves their stored history alone, and only the Now plate would never appear again.
>    Action: Your choice: say 'set F263 aside' here and I'll do it on F263's own thread; or keep it.
> 5. **A stray file I left on this branch**: While drafting I created an empty file, `.softfield/cards/f294-plan-tail.tmp`, by mistake. A planning job can't delete files, so ticket 02 now removes it (it's a one-line `rm` in that ticket's allowed commands). It does nothing until then.
>    Action: Handled by f294-02.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt, and directions go (adr)
> - F294: Sonnet takes Qwen's last attempt; directions removed (plan)

## The owner, 2026-11-26 09:10

> On point 2: I'd like to have a global good enough rule rather than per project tweaks, sounds like we're not adding anything yet which is probably what i want. we can review costs as we go if the weekly reports remembers to do that
> On point 4: remind me: could copilot do a direction job? i'm thinking that if claude is out, copilot could do a direction and qwen does an attempt 3 and when claude is back it just does the review and fixes whatever needs to be fixed?

## The lead, 2026-11-26 12:14

> Yes, Copilot can write the direction when Claude is out. Directions stay, written by Copilot; Opus stops writing them. The rule is one for every project, and the weekly report watches the costs.
>
> 1. **Yes, Copilot can write the direction: Claude out → Copilot's advice → Qwen's third try**: Copilot can't write files, but it already does two jobs like this while Claude is out: the stand-in checkpoint, and the pre-review that checks a finished card against its plan. In both, it reads the code and the runner keeps its reply. A direction works the same way: it reads the ticket, the diff, the test output and Qwen's thinking, and replies in 3–8 lines. The runner saves that reply as the direction, and Qwen's third attempt runs at once. Your idea matters more than I'd counted: 30 of the 71 directions since 1 Nov were parked waiting for Claude, so their tickets sat for hours. With advice, Qwen's third try passed 47%; without, about 31%. So the advice is worth keeping, and with Copilot it costs no Claude at all (about one Copilot credit; its month is about 10% used). If Copilot can't start either, Qwen tries alone. Nothing waits for Claude.
>    Action: ADR 54 item 4; ticket f294-03.
> 2. **When Claude is back: review, fix, or escalate**: That's how it would run. If Qwen's third try passes, it merges. The next checkpoint (Copilot standing in, or Claude) and the card's review read it, and Claude fixes what they find. If it fails, the ticket waits for Opus's escalation, as today. One risk: Copilot is untried at advice, and on the review bench it found only about 20% of the known problems. But explaining why a test failed is a narrower job, and the weekly report will show whether its advice helps Qwen pass more than the 31% it gets alone.
>    Action: ADR 54 item 5.
> 3. **Opus stops writing directions, and a direction no longer rewrites its ticket**: With Claude in, Sonnet does the third attempt itself, which costs less than Opus's advice plus the escalation that follows half of those tickets. Opus's direction is never needed, so its path and the parking go. Opus could also rewrite a wrong ticket in a direction; Copilot can't, because it writes no files. A wrong ticket now reaches the escalation, which can still rewrite it. F263 (Show the lead's direction on the Overview) still works: it shows Copilot's directions. The line's label for a ticket that failed twice changes to match (f294-04).
>    Action: ADR 54 item 6; tickets f294-03 and f294-04. The board's 'waits for its direction' stays.
> 4. **One rule for every project, reviewed in the weekly report**: Agreed: no per-project switch, so nothing is added there. Each weekly report will list the week's third attempts by who took them (Sonnet, Qwen after Copilot's advice, Qwen alone), how many passed, and what they cost including any escalation after them, against the $1.59 per ticket before. It waits for F59's weekly report job (Periodic review of the factory), already in the queue.
>    Action: ADR 54 items 7–8; ticket f294-05.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt; Copilot advises it when Claude is out (adr)
> - F294: Sonnet takes Qwen's last attempt; Copilot advises when Claude is out (plan)

## The owner, 2026-11-27 09:00

> I sent back your proposal “ADR 54: Sonnet takes Qwen's last attempt; Copilot advises it when Claude is out” (adr-54).
> - On its key point 3 (It runs as lead work does): I don't understand this point
>
> just to check i got it right, this is important. please lay out the logic somewhere.
>
> my try: after 2 failed local attempts, sonnet takes the third attempt. if claude is out, copilot does a direction and local tries a 3rd time. with no copilot and no claude, qwen tries a third time anyway. on a 3rd attempt fail, opus will do the escalation when it's back. this means opus directions are gone, but direction as a job still exist as copilot will do it sometimes.
>
> this should be cheaper because directions lead to success only about half the time so the other half of the time an opus direction + opus escalation had to happen.
> we're replacing the opus direction (somewhat expensive) by a sonnet take over on the last attempt, which should lead to better success rate and avoid the opus escalation takeover.
> when claude is out, copilot can advise and have a better 3rd attempt success rate (or at least similar than before, but at least without the opus direction, so still cheaper).
> I do wonder if in most cases opus will take over the escalation after a qwen fail x2 + copilot direction + qwen fail rather than qwen fail x2 + sonnet, which would succeed more potentially and be cheaper? hmm. I wonder if the copilot take over here makes things a bit more complex for little claude token gains to just keep the factory busy, wdyt

## The lead, 2026-11-30 21:13

> You had the flow right. I've laid it out as steps in ADR 54, under "How a developer ticket runs". I agree with your doubt about Copilot and have dropped its step: when Claude is out, the ticket waits for Sonnet.
>
> 1. **Your summary is right, with one change: Copilot is out**: Attempt 1 and 2: Qwen. Attempt 3: Sonnet does the work itself, taking the place the Opus direction had. If it fails, Opus escalates when Claude is available, as today. The steps are in ADR 54 under 'How a developer ticket runs', and the card's Outcome points there. The change from your summary: when Claude is out, the ticket now waits for Sonnet. It doesn't go to Copilot's advice plus Qwen (point 3). Qwen takes attempt 3 itself only when nothing else in the factory can start, so the line never idles. Your reason for the saving is right too: today half of the Opus directions are followed by an Opus escalation as well, about $1.59 per ticket. Sonnet doing the work costs about $0.50, and rarely needs Opus after it.
>    Action: ADR 54, rewritten around that flow.
> 2. **What key point 3 meant, in plain words**: Claude has two brakes on developer work. Sonnet may take a developer ticket only while Claude's 5-hour window is under half used, and only when no lead ticket is waiting. They keep room for the lead's own work. Lead work, which includes today's Opus direction, has only one brake: Claude's real limit. Point 3 says attempt 3 uses the direction's single brake, because it replaces the direction. Example: the window is 70% used and three lead tickets wait. A normal Sonnet developer job couldn't start, but attempt 3 can, just as the direction could have. Without this, Sonnet would almost never get attempt 3: there are 150-odd tickets ready, so a lead ticket nearly always waits.
>    Action: ADR 54 item 3, reworded with this example.
> 3. **You're right about Copilot: it saves less Claude than waiting for Sonnet**: When Claude is out, compare the two paths in Claude dollars. Copilot's advice, then Qwen: Qwen passed 47% of third tries even with Opus's advice, and Copilot's advice is likely weaker. So about half or more still end in an Opus escalation at $1.90, roughly $1.00 of Opus per ticket. Waiting for Sonnet: about $0.50, with Opus rarely needed after. Copilot would have to get Qwen to about 70% to break even, and it adds a job to keep working. Waiting costs only time, which you said you don't mind, and the line keeps going with other tickets meanwhile. So the plan keeps one safety net: if Claude is out and nothing else can start, Qwen takes attempt 3 alone, so the factory never stands still.
>    Action: Copilot's direction moves to 'Alternatives turned down'; new ticket f294-06 (the idle fallback).
> 4. **Directions are fully gone, for everyone**: No model writes a direction any more. Attempt 3 keeps the direction's place in the queue and its 'park until Claude is back'. Its prompt, its advice file and its ticket rewrite go. A wrong ticket reaches the escalation, which can still rewrite it. The board's 'waits for its direction' becomes 'waits for Sonnet's last try'. That's a wording change only, so no mock-up.
>    Action: Tickets f294-01 (attempt 3 in the direction's place), f294-03 (removal), f294-04 (the pages' words).
> 5. **F263, Show the lead's direction on the Overview, would have nothing to show**: F263's three tickets (store each direction, show it in Now and in While you were away) build a view of advice that no direction job will produce any more. They're near the end of the queue. I recommend setting F263 aside: a Sonnet attempt 3 shows on the Overview like any other attempt.
>    Action: Your choice: say 'set F263 aside' here and I'll do it on F263's own thread; or keep it.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt, in place of Opus's direction (adr)
> - F294: Sonnet takes Qwen's last attempt; directions removed (plan)

## The owner, 2026-12-01 04:13

> On point 1: On Qwen takes attempt 3 itself when there is nothing else to do, at this point copilot should have a look first, the same way it does pre-reviews. Help Devs but when it's the only.thing.left. Only last resort. Copilot is free and dev could do the guidance but agreed on the rest. This means direction is not completely gone but should be ratre

## The lead, 2026-12-01 04:31

> Agreed: at the last resort, Copilot advises Qwen first, as it does for pre-reviews. ADR 54, the card and the tickets now say so, and all six tickets pass the ticket check.
>
> 1. **Agreed: at the last resort, Copilot advises before Qwen's attempt 3**: When Claude is out and nothing else in the factory can start, Copilot reads the failed work and writes advice, the same way it does a pre-review. Qwen then takes attempt 3 with it. It costs no Claude, and advice did help Qwen before (47% of attempt-3s passed with Opus's advice, against about 31% of retries without). If Copilot can't start either (its month's pace), Qwen tries with the test output alone. This goes before Copilot's pre-review, since it frees a ticket. So directions stay, but rare: only Copilot writes one, and only at that last resort. Opus writes none, and a direction no longer rewrites its ticket.
>    Action: ADR 54 items 4–5 and the flow updated; tickets f294-03 (Opus's direction and the ticket rewrite go) and f294-06 (Copilot's advice, then Qwen).
> 2. **The weekly report splits Qwen's attempt-3s in two**: Each week it lists attempt 3 by who took it: Sonnet, Qwen after Copilot's advice, or Qwen alone, with pass counts and dollars. That shows whether Copilot's advice actually helps Qwen.
>    Action: Ticket f294-05 updated.
> 3. **F263, Show the lead's direction on the Overview, now shows only rare directions**: With directions kept for Copilot's last resort only, F263's view would rarely have anything to show. Its tickets would still work. I recommend setting F263 aside, since three tickets is a lot for a rare event; keeping it costs only those tickets.
>    Action: Your choice: say 'set F263 aside' here and I'll do it on F263's own thread; or keep it.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt, in place of Opus's direction (adr)
> - F294: Sonnet takes Qwen's last attempt; Copilot advises only as the last resort (plan)

## The owner, 2026-12-01 04:47

> I sent back your proposal “ADR 54: Sonnet takes Qwen's last attempt, in place of Opus's direction” (adr-54).
> - On its key point 6 (One rule for every project): What's that line about. There is no info in this aft, give an example
> - On its key point 8 (Browser tests stay in their feature's ticket): How is that relevant to this adr

## The lead, 2026-12-01 07:37

> I've reworded item 6 of ADR 54 with a before-and-after example of the setting, and taken item 8 out of the ADR.
>
> 1. **What the setting line is, with an example**: The factory's settings file on your machine, `~/.config/softfield/factory.toml`, has a `[roles]` table. It lists which agents may take each kind of job, in order. Today the line for attempt 3 reads `last-attempt = ["local-qwen3.6-35b-a3b"]`, so only Qwen. Once ticket f294-01 is on main, I change it to `last-attempt = ["claude-sonnet", "local-qwen3.6-35b-a3b"]`: Sonnet first, Qwen if Sonnet can't. That one line turns the new flow on for every project at once, with no per-project setting. Putting Qwen back alone turns it off. The ADR now shows both versions.
>    Action: ADR 54 item 6 rewritten with the before and after.
> 2. **Browser tests: not relevant to the ADR, so it's out**: You're right. It answered this card's first question (should browser tests be split into their own ticket?), which isn't a decision about who takes attempt 3. The answer stays on the card: no split, because only one of the three Projects-page tickets got stuck on its browser tests. I've taken it out of the ADR. The ADR now has 7 decisions.
>    Action: Removed from ADR 54; the card's notes still hold the answer.
>
> Proposals:
> - ADR 54: Sonnet takes Qwen's last attempt, in place of Opus's direction (adr)
> - F294: Sonnet takes Qwen's last attempt; Copilot advises only as the last resort (plan)
