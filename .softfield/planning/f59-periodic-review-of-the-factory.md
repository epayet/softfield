# F59: A weekly report page: the factory's numbers over time and the lead's read

The planning thread behind F59's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-10-23 22:25

> I want a report page where I can read and browse previous reports. I'd say weekly, it could be a weekly task by the runner then the tokens are freshly back. I'm thinking something similar to /insights in principle but tailored to this factory. e can talk about what to put on there. Graphs over time would be nice. Jobs done by which agents, time spent, success rate, suggestions for improvement. It should have a global view and a per project view. I want to see how helpful the local agents are. Number of milestones done, where the tokens are being spent   give me more. Can start simple and add.more.larer

## The lead, 2026-10-26 23:12

> I've drafted the plan for F59 on its branch: four tickets, a mock-up of the new Reports page and the card's plan. Every number in the mock-up comes from the metrics database except the savings tile, which is made up; the four tickets pass the ticket check.
>
> 1. **The page works out the numbers; Claude writes only the words**: I'd change one thing in your idea. Claude shouldn't write the report's numbers each week. Everything you asked for is already in the metrics database: jobs by agent, time, success, dollars and milestones. So the page works them out every time it opens. That makes every week since 30 Sep readable as soon as it's built, the numbers can't drift from the data (planner answers have been wrong before when not read from the code), and a section added later shows for old weeks too. The weekly job writes only the read: what changed, whether it's good, what went wrong and its ideas, using the same numbers the page shows.
>    Action: Plan D1 and D3; ticket 01 works out the numbers.
> 2. **Weekly, right after Claude's weekly allowance comes back**: Agreed. Claude's seven-day allowance resets on Mondays at 16:00 UTC. At its first pick after that, the runner writes the report for the week just ended (Monday to Sunday, named by its Monday: "Week of 19 Oct"). It writes it once, even across restarts, on Opus. A review costs $1.83 on average, so a report should cost about $2–4 a week.
>    Action: Plan D2 and D6; ticket 03.
> 3. **Whole factory or one project, and the report is kept in the repo**: The page has a switch at the top: Whole factory, softfield, travel-companion. Each week's read is one file, .factory/reports/<monday>.md, in Softfield's repo. It has a whole-factory section and a section for each project that ran jobs that week, and the page shows the section you chose. A file in git is backed up, and another frontier model can read it too.
>    Action: Plan D4 and D5.
> 4. **What the first version shows**: A strip of weeks you can browse (This week, numbers so far, then every past week), with the newest open. Then six tiles, each beside the week before: milestones done, tickets merged, Claude's dollars, the local developer's pass rate, timeouts (what F150 asked for before it was removed), and dollars saved by delegating. Then the lead's read with its ideas, and four graphs over the weeks: where Claude's dollars went, how often the local developer passed, hours by agent, and dollars beside milestones done. Last, a Who did what table.
>    Action: Plan D4; ticket 02 builds the page.
> 5. **How helpful the local developer is: the first answer**: Last week (19–25 Oct) Qwen passed 80 of its 104 attempts (77%), up from 36% the three weeks before, and timeouts fell from 14 to 4. By project it passed 88% on Travel companion (53 of 60) and 61% on Softfield (27 of 44). The report will show this every week, which also keeps answering F167 (Is the split between local developers and the lead smart and cheap?).
>    Action: Nothing now. Once the page is built, F167 can be archived with a link to it.
> 6. **Last week, planning cost more than building**: Planner replies took $149.80 of Claude's $305 (49%), which is more than lead tickets and reviews together ($135.60). That's 58 replies at $2.58 each. My guess is that each reply re-reads a long thread. The weekly read is meant to find things like this. Since it's already visible, I suggest planting it now: "Planner replies cost half of Claude's week (19 Oct: $150 of $305, $2.58 a reply): find what makes a reply cost that much and cut it, keeping planning on Opus."
>    Action: Paste that text into the Plant box if you agree.
> 7. **More to add later**: In the card's Later list, each one a section that will also show for past weeks: your own time (replies, approvals, how long things waited on your desk; F86, idea: tracking time the human spent on a project), planning rounds and dollars per approved plan, cost per merged ticket and per changed line by agent and project, ratings by kind of work (F80, Developer rating could be more tailored to the type of work), how much of each weekly allowance was used and when it ran out, why tickets were blocked, and the disk space the runs took (F175).
>    Action: These stay in the card's Later list; tell me which to bring into the first version.
> 8. **Ideas from the report can be planted**: The read writes each idea as a quoted line, the same form F164 (Plant a review's ideas straight from the review) uses. At first they show as plain quotes. A stretch ticket adds F164's Plant and Plant and ask the lead buttons once F164 is built.
>    Action: Plan D7; ticket 04 (stretch).
> 9. **Nothing on your desk**: A report asks nothing of you, so it never shows in Needs you or the notices. You open Reports when you want to.
>    Action: Plan D8.
> 10. **One more tab, and the Agents page overlaps**: Reports goes after Timeline, which makes 11 tabs. That's a lot on a phone. The Agents page's Efficiency table shows totals since the start with short headings, and Reports will cover most of it by week. I suggest keeping Agents for now. Once the ratings section (in Later) is on Reports, Agents can be folded into it.
>    Action: Nothing now; I'll raise it again when the ratings section is added.
> 11. **Who builds it, and when it runs**: Four tickets. 01 the local developer: the week's numbers, following the savings code. 02 the lead: the page and its graphs, because page and script work cost developers hours in F19 and F28. 03 the lead: the weekly job, in protected runner code, test-first. 04 the local developer: the Plant buttons, a stretch ticket that waits for F164. Ticket 02 also waits for F132 (The overview shows the whole factory), ticket 02. F59 sits near the end of the board (place 90), so drag it up if you want it sooner: at about 32 minutes a ticket, it's about two hours of work.
>    Action: Approve the plan to queue the tickets.
>
> Proposals:
> - F59: a Reports tab, one report a week (plan)
> - The Reports page, Today and Proposed (mockup)

## The lead, 2026-10-27 00:53

> Approved by the owner on 2026-10-27: approved plan/f59: queued f59-01-reports-week-numbers, f59-02-reports-page, f59-03-weekly-report-job, f59-04-report-ideas-plant

## The owner, 2026-12-14 23:22

> 'read written' doesn't make sense. -- choosing a week by horizontal scroll doesn't scale, should be some kind of select box. -- i want new reports to appear with a need you if i haven't looked at it yet. -- i want a notification when a new report comes in. -- i'm not sure a report came in this week? -- this week in numebers is helpful, but i want to see the same thing in graph quite close to it as well, or in the same order down below in the page to see evolution over time -- the page is way too slow to load, are the stats pre-computed? -- the lead's read (not a fan of the title) is long to read and text blobby, should be more digestable. -- i want to see a list of features that got shipped and signed off for each project, should be brief, in the all projects page, broken down per project. this is to see all achievements done -- the who did what is kinda useful, but it would be more useful if i could change the sorting -- i want to see a split of work per project in the whole factory view, to see what projects the factory did the most work on during that week

## The lead, 2026-12-15 01:43

> I've answered each of your 11 notes below and drafted the plan for them: nine tickets (f59-06 to f59-14) and a mock-up, `.softfield/cards/f59-mockup/reports-v2.html`. Nothing is queued until you approve.
>
> 1. **Did a report come in this week?**: Yes. The report for 7 to 13 Dec was committed on Monday 14 Dec at 20:44 UTC, after Claude's weekly allowance came back that afternoon. It is the week /reports opens on, with its four ideas and a memory change. It probably looked missing for two reasons: the strip puts "This week, from 14 Dec" first, and that week can't have a report until next Monday; and nothing told you a report had arrived. The select box (point 2) and the desk item (point 3) fix both.
>    Action: Nothing on its own: f59-07 and f59-11 cover it.
> 2. **"read written" goes, and a select box replaces the strip**: Agreed: the strip gets one chip more every week. Proposed: one select box, newest week first, with previous and next links either side so you can still step week by week on a phone. The running week reads "This week, so far". A week with a report reads "Week of 7 Dec · report", any other just "Week of 16 Nov". "read written" and "numbers only" go with the strip.
>    Action: Ticket f59-07 (developer).
> 3. **A new report shows in Needs you, and your phone is notified**: This reverses D8 ("no desk item"), and I agree with the change: each report now carries ideas and memory changes that wait for you, so it does ask something of you. One step does both: when the report is committed, the runner adds an item to Needs you. Like every other item there, it sends the phone notification "A weekly report is in", which opens that week. It clears when you open that week on any scope. It disappears at once and is settled at the runner's next pick, the same as your other actions. It does not wait until you have dealt with every idea: that would keep it on your desk for weeks.
>    Action: Tickets f59-11 (lead: the runner side) and f59-14 (developer: the desk and the page).
> 4. **The graphs sit in the numbers themselves**: Rather than repeating the tiles as graphs lower down, each tile gets a small line of its number over every week, with the shown week marked. That puts the history right beside the number and in the same order. Two of today's four graphs then repeat the tiles (the pass rate, and dollars with milestones done), so they go. "Where Claude's dollars went" and "Hours worked" stay, because no tile shows them. If you want bigger graphs in tile order further down as well, say so. I'd hold off: it doubles the page on a phone.
>    Action: Ticket f59-08 (lead).
> 5. **Why the page is slow: nothing is stored, and the code repeats a lot of work**: Right, nothing is pre-computed: D1 had the page compute every number each time it opens. The cost comes from how it was built. For each of the 13 weeks, the page reads all 3,808 jobs twice, re-sorts them, works out the savings milestone by milestone, and reads all 2,460 of your presses again. I haven't timed it, since a planning job can't. I'm keeping 'nothing stored' and fixing the repeated reading instead: one read of each table per page, sorted into weeks, giving exactly the same numbers. f59-06 times the page before and after on a copy of the live database's size. Only if it is still slow would I propose saving finished weeks, as a decision of its own.
>    Action: Ticket f59-06 (lead), first in the card.
> 6. **A new title instead of "The lead's read"**: I recommend "The lead's report": it matches the tab and says what it is. Other options: "In short, from the lead", "The lead's notes" or "What the lead saw". The ticket says "The lead's report"; if you prefer another, tell me before you approve and I'll change it.
>    Action: Your choice; f59-12 renames it.
> 7. **A shorter report that's easier to skim**: This week's whole-factory section ran to about 900 words of paragraphs. The new brief asks for a set shape: "In short" first (three one-sentence bullets, the verdict first), then "What changed" and "What went wrong" as bullets, at most six each, written like "130 merged (119)". About 300 words per section. The page shows In short open and folds the other sections, each with a count. The ideas and the memory change stay as they are. Reports already written still show whole.
>    Action: Ticket f59-12 (lead: the prompt is in a protected file).
> 8. **What each project shipped and signed off, together with the split of work**: I've combined your two notes into one panel, "Each project this week", right after the numbers. Each project gets its share of the week's work as a bar, one line of facts, and a short folded list of the milestones you signed off. For 7 Dec: softfield 42% (55 tickets merged, 12 signed off), travel-companion 30% (39, 12), video-game-guide 25% (32, 10). On a project's own view, only its list shows. I've put it in the report's Whole factory view, which I read as your 'all projects page'. If you meant the Projects page instead, as a list of everything ever shipped, tell me and I'll move it there.
>    Action: Tickets f59-09 (developer: the data) and f59-10 (lead: the panel).
> 9. **Measure a project's share by tickets merged, not hours**: Hours would skew the split. Qwen is slow, so softfield, where it worked 50 hours, would show 71% of the factory's time but only 42% of the tickets merged. Tickets merged is the fairer measure of what each project got. Hours and dollars are still on each project's line of facts. If you'd rather measure by Claude's dollars or by hours, say which.
>    Action: Built as described in f59-10 unless you choose otherwise.
> 10. **Who did what can be sorted**: Tap any column heading to sort by it, and tap again to reverse; there's no reload. The default changes to most dollars first, which this week puts the planner ($182) at the top. A line above the table says how it is sorted. You can try it in the mock-up.
>    Action: Ticket f59-13 (developer).
> 11. **The mock-up**: One file with a Today / Proposed switch, using this week's real numbers. On a wide screen the two sit side by side. Dashed green outlines mark the changes, and the two graphs that go are greyed out. The small lines for weeks before 30 Nov are counted in UTC weeks, so they may differ from the page by one or two.
>    Action: Read it; every UI ticket names it as the picture to build.
>
> Proposals:
> - F59, A weekly report page: the second round from your notes (plan)
> - F59 mock-up: Reports, second round (mockup)

## The lead, 2026-12-15 18:55

> Approved by the owner on 2026-12-15: approved plan/f59: queued f59-06-reports-one-pass, f59-07-week-select-box, f59-08-tiles-with-lines, f59-09-week-by-project, f59-10-each-project-panel, f59-11-new-report-on-the-desk, f59-12-shorter-report, f59-13-who-did-what-sorts, f59-14-opening-a-report-clears-it

## The owner, 2026-12-22 21:07

> the tiles with the numbers and the small graphs are good with the number from the previous week, but i can't browse the history and hover different dates like i could in a normal graph. i do like the size of it at the top though. maybe some more detailed and bigger graphs could be at the bottom, like where claude's dollars went and hours worked for example? these are proper graphs. -- make the project selection a picker as well,  keep the current project order. it's fine to have the archived ones, but should be clear they are now archived, and not first. -- also when listing to what was signed, it should link to it as well

## The lead, 2026-12-23 01:46

> I've drafted three tickets for your three notes, and a mock-up you can hover: `.softfield/cards/f59-mockup/reports-v3.html`. The tickets pass the ticket check, but I couldn't open the mock-up in a browser from here.
>
> 1. **Full-size graphs lower down, one for every number in the tiles**: Agreed, and I was wrong last round to advise against them. The tiles keep their size and small lines. Lower down, where today's two graphs are, a "Week by week" block has a proper graph for every tile number: hover a week, or tap it on a phone, to read its date and numbers. The week you're viewing is marked on each one. Tapping a tile jumps to its graph.
>    Action: Ticket f59-19 (lead).
> 2. **Eight graphs, not eleven**: One graph per tile would make nine new ones, a very long page on a phone. I paired related numbers, which gives six new graphs in the tiles' order: tickets merged with milestones done; Claude's dollars; developer attempts passed and not passed; timeouts with escalations; savings; your time with what waited for you. Today's two sit among them. The page still gets longer by about six graphs.
>    Action: Built this way in f59-19 unless you'd rather have one graph per number.
> 3. **Claude's dollars get a history too**: "Where Claude's dollars went" only shows the week you're on, so you can't see how the split changed. One of the new graphs shows every week's dollars split into planning replies, lead tickets, reviews and everything else. The one-week graph stays beside it because it has the full detail.
>    Action: Part of ticket f59-19.
> 4. **The savings graph will mostly sit below zero**: With the full history in view, delegating cost more than it saved in 12 of the 14 weeks. The best week was 7 Dec, at $0.61. The report of 14 Dec blames reviews: each milestone pays for a whole review, often for one or two Qwen tickets. That report's idea 4, folding a project's small "simpler" cards into one milestone with one review, goes straight at this.
>    Action: Plant idea 4 from the report of 14 Dec if you haven't yet.
> 5. **The project becomes a select box**: It works like the week's box and sits just above it: Whole factory, then travel-companion and softfield, then a group named Archived with the other five, each reading "coucou · archived". Both groups keep your project order. Archived projects came first until now because three of them still hold places 1 to 3 in that order.
>    Action: Ticket f59-17 (developer).
> 6. **Signed-off lines link to their card**: Tapping a line opens that card's page, with its review and what changed. It opens in the card's own project, so travel-companion's M14 can't open another project's M14.
>    Action: Ticket f59-18 (developer).
> 7. **The mock-up**: It has a Today / Proposed switch, using the real numbers of all 14 weeks. The new graphs answer to hover and tap, so you can try them. Dashed green outlines mark what changes. The hours and the dollars by kind of job come from my own database query, so an October week can differ slightly from the page.
>    Action: Try the graphs in Proposed.
>
> Proposals:
> - F59, A weekly report page: the third round from your notes (plan)
> - F59 mock-up: Reports, third round (mockup)
