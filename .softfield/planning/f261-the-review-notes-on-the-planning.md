# F261: A short review on the card's thread, with the whole review one tap away

The planning thread behind F261's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-17 19:48

> The review notes on the planning sign off are a sub part of the whole review but it's a big part and when I look at the whole review I have to scroll down a lot. Keep the important info on planning conversation and then I can dig through the whole review

## The lead, 2026-11-17 19:57

> I've drafted a plan for F261: the review on a card's thread becomes one short plate, with a link to the whole review. There's a mock-up of it, and two tickets that pass the ticket check.
>
> 1. **Where the scrolling comes from**: On a card's thread, the review sits between your note and the conversation, with every part open. On F251, Show how long the computer has been on in the top bar, What changed alone is two paragraphs (about 840 characters), How to test is 5 steps, and 'Decisions waiting for you: None.' comes after that. The last 12 reviews all said 'None.' there. So the lead's latest message starts about a phone screen down.
>    Action: The plate in point 2.
> 2. **The thread keeps what you act on; the rest is behind a link**: The plate shows, in order: 'Needs your answer' (only when a decision really waits for you); 'In short', two lines on what the card does now; a count for Done when (for example '3 met · 1 your check'), writing out only the lines you have to check yourself; How to test, folded with its step count; Sign off; then 'The whole review ›', which says what's there (What changed, the decisions made along the way, what it cost). What changed leaves the thread: it stays in full on the card's page.
>    Action: The mock-up `.softfield/cards/f261-mockup/thread-review.html` (Today and Proposed, with F251's real review), and ticket f261-02.
> 3. **'In short' is a new line the review writes**: The cheaper option is to show the first sentence of What changed. That works for F251, but on most reviews the first sentence covers only one part, and it never says whether the work matches the plan. So I'd have the review write 'In short' itself: at most two lines, the same plate the lead's messages already open with. It costs one small lead ticket for the prompt, and the review writes about 50 more words. Old reviews fall back to the first sentence of What changed.
>    Action: Ticket f261-01, review writes in short (lead).
> 4. **How to test: folded or open?**: I folded it: you test once, but you open the thread many times. Once it's folded, the whole review plate fits in under half a phone screen. The other option is to leave it open, since it's what you do before Sign off. That adds about 5 lines and is still much shorter than today.
>    Action: Folded, unless you say open. It's one line in f261-02.
> 5. **It overlaps F216, A shorter, consistent review page**: F216's decision D13 adds 'Decisions made along the way' to the thread's review, which would make it longer again, and its ticket f216-03 builds that. This plan replaces D13: on the thread, those decisions become a count in the whole review's link. Both tickets wait for F216's (01 for f216-01, 02 for f216-03), because they change the same prompt lines and template. f216-03 does a few lines' work that f261-02 then undoes. That costs less than replanning F216, so I've left F216 as it is.
>    Action: Nothing on F216. The card doc says that D2 replaces F216's D13.
> 6. **Who builds it**: 01 goes to the lead, because the review's prompt is in the protected `runner/` folder. 02 goes to a developer: it's a template, `thread.py` and some CSS, and it follows two examples already on the same page (the lead message's In short plate and the thread's folds). On the board, F261 sits behind F216, so it can't start before F216 is done anyway.
>    Action: Approve the plan. The tickets queue in F261's place on the board.
> 7. **Pictures for the review**: The card doc lists `/planning/f251` and `/planning/f216` under Before and after. The review will take pictures of them and check them against the mock-up.
>    Action: Nothing.
>
> Proposals:
> - A short review on the card's thread (plan)
> - F261 mock-up: the review on a card's thread (mockup)

## The lead, 2026-11-17 20:28

> Approved by the owner on 2026-11-17: approved plan/f261: queued f261-01-review-writes-in-short, f261-02-thread-review-short-plate; F261 goes last on the board

## The lead, 2026-12-08 12:28

> Merged F370 here: Decisions made along the way don't belong to the planning…

## The owner, 2026-12-08 12:28

> From F370, merged here:
> Decisions made along the way don't belong to the planning sign off card, they belong in the whole review

## The lead, 2026-12-08 12:34

> I agree with your note from F370. The F261 plan already takes "Decisions made along the way" off the thread, but its ticket didn't say so outright, so I've drafted a replan that adds it. The edited ticket passes the ticket check.
>
> 1. **Decisions made along the way leave the thread**: Agreed. Today they show in full on the thread's review plate, because F216, A shorter, consistent review page, added them there (its decision D13). F261's plan already took them out: they stay in full on the card's page, and the thread only counts them in the link ('The whole review › … 2 decisions made along the way …'). But ticket f261-02's Done when only said What changed leaves the thread, so a developer could have kept the decisions.
>    Action: A replan of ticket f261-02-thread-review-short-plate: its Done when now says that What changed and Decisions made along the way both leave the thread and stay only on the card's page. F261's decision D2 says the same, with your words from F370.
> 2. **No need to pause**: F261 is about 30th on the board and its tickets wait for nothing else now (F216 is done), so the runner won't reach f261-02 before you approve. Only its Done when changes; the mock-up already showed the decisions as a count in the link.
>    Action: Approve the replan.
>
> Proposals:
> - Decisions made along the way stay in the whole review (replan)

## The lead, 2026-12-08 19:00

> Approved by the owner on 2026-12-08: approved plan/f261: queued nothing; changed f261-02-thread-review-short-plate

## The owner, 2026-12-25 09:11

> Better but the checks met or not met and the quotes for the stuff I need to check is really unclear. Especially when it says 'like step 3 above' it doesn't make sense. But to be honest I never look at those anyway so either collapse or maybe even don't show and leave it for the full review. I'm interested in what changed how to test and ideas. A other thing is missing its the memory update suggestions. I actually just learned it was under lessons so we could include a collapsed section top level in planning review that says lessons and memory update or somrbtjng better with this

## The lead, 2026-12-25 09:19

> I've drafted a second round for F261: three small tickets and a new mock-up built on F420's real review. The tickets pass the ticket check, but I couldn't open the mock-up in a browser.
>
> 1. **The met / your check count and its quotes leave the thread**: Agreed. They stay in the whole review, under 'What it was meant to do'. I'd keep one exception: when the review says part of the plan is not done yet, that line still shows under In short, as 'Not done yet'. Signing off would close the card without it. It's rare: 8 of the 200 reviews that have this list.
>    Action: Ticket f261-03. Tell me if you'd rather hide the 'Not done yet' line too.
> 2. **What changed comes back, as a closed fold**: The first round moved What changed to the whole review, and you do want it on the thread. It comes back just above How to test, closed, with its count ('4 points'). In short stays open above it. The other option is to leave What changed open, which adds roughly a third of a phone screen or more before Sign off.
>    Action: Ticket f261-03. Closed, unless you say open.
> 3. **A new fold: Lessons and memory**: You're right that they were missing: a review's memory suggestions have never shown on a card's thread, only on the Memory page and under Lessons in the whole review. The new closed fold sits under Ideas from this review. The suggestions come first, with the same buttons as on the Memory page, then the lessons. Its count says what waits for you, such as '1 to keep or drop'. When nothing waits, it counts the lessons. The Lessons fold in the whole review gets the same name.
>    Action: Ticket f261-04, after f261-03.
> 4. **The hidden cost: a check only you can do could get lost**: 150 of those 200 reviews have at least one 'your check' line, for something the tests can't show. Nothing makes the review repeat it in How to test, so hiding those lines alone could lose one. With this ticket, the review writes each one as a step in How to test, still at most 5 steps. It also stops lines that point elsewhere, like 'step 3 above'. Reviews already written stay as they are.
>    Action: Ticket f261-05, a small one for the lead because the review's instructions are protected.
> 5. **One idea from this review no longer fits**: Idea 3 suggests showing each card's In short and its 'met / your check' count on the desk's To sign off rows. You've just said you never look at that count. The In short half could still help you choose which card to open.
>    Action: If you plant idea 3, press Edit first and take the count out.
> 6. **The mock-up**: It shows F420's review as it is on its thread today, and as proposed. Lessons and memory is drawn open so you can see inside, but it is closed on the real page. The 'Not done yet' line is drawn separately, as an example.
>    Action: Look at the mock-up `.softfield/cards/f261-mockup/review-folds.html`.
>
> Proposals:
> - The review's folds on a card's thread, second round (mockup)
> - F261, second round: what changed, how to test, ideas, and lessons and memory (plan)

## The owner, 2026-12-25 09:28

> Give me examples of checks only I could do that were worth it I never used it. Looks good otherwise just checking

## The lead, 2026-12-25 09:45

> You have used them: you did the checks through How to test or by using the thing, without reading those lines. The plan stays as it is.
>
> 1. **F256, The alignments of the top bar: only your eye caught it**: The tests measured the bar and every measured line was met. The one line left to you was 'the look on your own desktop, in both themes'. You looked and wrote that the boxes were aligned but the text still wasn't. You were right: the words sat at different heights, and a second ticket fixed it.
>    Action: Nothing: fixed by f256-02.
> 2. **F122, New project from the Projects page: the first real use**: The line left to you was to start a small app for real, because no project had gone through the whole path yet. You pressed Start and the new project appeared twice until you reloaded. The tests had missed it.
>    Action: Nothing: fixed by f122-06.
> 3. **F204, Publish Softfield: a computer the factory doesn't have**: The line left to you was an install on another computer from the README alone. You tried a fresh install, and Claude's question about a strange folder made you stop and ask. Your next message asked how anyone would know about a new version. That led to a ticket explaining the folder question, and to the `softfield update` command.
>    Action: Nothing: the tickets are on F204.
> 4. **Stampu's M17 and M18: the same kind of find**: By using Stampu for real, you found that no answer had ever drawn a map (M17) and that no live price check had ever run (M18). Both had already passed their reviews. I couldn't read those reviews as they were then, so I don't know whether a line asked you to check this.
>    Action: Nothing: both went back to planning on their own threads.
> 5. **Many of the other lines aren't worth your time**: The useful ones ask for your eye, a first real use, or a device or account the factory doesn't have. Many others only say that something hasn't happened for real yet, such as 'a real escalation: none has been parked since the merge'. You can't do much with those, so hiding the list from the thread is right. What's worth doing reaches you as a step in How to test, the part you do read.
>    Action: Keep ticket f261-05 (each check becomes a step in How to test) as drafted. It is what stops a find like F256's from getting lost.
