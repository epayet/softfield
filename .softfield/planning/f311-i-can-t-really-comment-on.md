# F311: Undo a wrong merge in one press, and the lead merges less

The planning thread behind F311's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-26 09:10

> I can't really comment on a merge. If it merged something that i want to keep the original note separate or tweak it, i can't. It merged with a non planted seed recently about engineering taste that i wanted to explore further but didn't leave many notes on that yet, it assumed it was the same thing as something more recent planted

## The lead, 2026-11-26 12:11

> I've drafted a plan for F311: three tickets, a mock-up of the split button on both merge pages, and a fix for the taste card that was merged away. Approving the plan queues the tickets.
>
> 1. **Why it merged your taste idea**: F307's note (the factory's memory) said it 'leads into my idea to manage and influence global engineering taste'. I read 'leads into' as a repeat and merged F307 into F180, How does one mould their taste in the factory, because F180 was older. Then I renamed F180 'The factory's memory…' and planned it as memory: an ADR draft and ten tickets on its plan branch. So the taste question has no card of its own now. The instructions for this job ask for a merge whenever a card repeats another 'even in other words', and say nothing about cards that are only related.
>    Action: Ticket f311-01: merge only cards that ask for the same thing. A card that is only related to another gets that card named in a point, with no merge. A kept card's title still covers its own note.
> 2. **Why you couldn't comment on the merge**: There's no way to do it today. On F307's page, the merge point shows 'Comment…' but the page has no Send box, so a comment written there goes nowhere. On F180's page, 'Merged here: F307' is just a link. The proposal page says 'To undo it, say so on the kept card's thread'. That was F49's plan: you ask, and I propose a seed that plants the card again. But the runner only plants seeds from the general thread and refuses one from a card's thread, so that path never worked.
>    Action: Tickets f311-02 and f311-03 replace it with a button. The dead Comment boxes and the 'say so on the thread' line go.
> 3. **A 'Not a repeat: split it back' button on both pages**: Every merge gets the button: under 'Merged into…' on the page of the card merged away, and beside 'Merged here…' on the kept card's page. When you press it, a dashed 'Splitting back at the runner's next pick' shows at once. At the next pick, with no Claude job, the runner undoes the merge. The card comes back exactly as it was, on the board, with its own thread open again. Its section leaves the kept card's notes, and both threads say what happened. If the kept card already has drafts on its plan branch, I'm queued there to check they still fit. The mock-up shows both pages, Today and Proposed, and a third view of the moment after the press.
>    Action: Mock-up split-back.html. Tickets f311-02 (mine, the runner part) and f311-03 (a developer, the button).
> 4. **Your taste idea, now: plant it again rather than split it**: For this merge, the button would give the wrong result. F180 now holds the whole memory plan, so splitting F307 back out would leave memory drafts on a card called 'taste' and send F307 back to an empty thread. It's simpler to keep F180 as the memory card and plant the taste idea fresh. One challenge: on F180 I said your taste lines belong in owner.md, and I still think that's where they end up. The new card is for exploring how taste gets moulded, not for a second file. Text for the Plant box: 'Engineering taste: how do I mould and influence the factory's engineering taste across projects? Originally F180 (How does one mould their taste in the factory), merged into the memory card by mistake. To explore: what taste means here beyond owner.md lines, examples from past reviews where the factory went against my taste, and how I would steer it on purpose.'
>    Action: You paste it into Plant on /planning. A seed can't be planted from this thread yet.
> 5. **Keep merging without asking**: I'm not proposing that I ask before every merge. F49 (don't ask me to merge, just do it) was your call, and most merges are right. The fix is fewer wrong ones (point 1) and a one-press undo (point 3). Once a card is split back, you tweak its note by writing on its own thread. Editing a card's notes in place is a separate card if you want it.
>    Action: Nothing to build.
> 6. **The plan: three tickets**: Two are mine, because the runner and the instructions are protected: f311-01, the merge rule (small), and f311-02, the split request (it follows the Remove seed request). The third, the button, goes to a developer once f311-02 is on main. f311-01 can run alongside, so the line never waits on a single lead ticket. At about 24 minutes a ticket, that's roughly an hour and a quarter of work. The split replaces F49's undo by asking. It adds no table and no setting.
>    Action: Approve the plan, then place F311 on the board where you want it.
> 7. **A wrong ADR title on F180's page**: F180's draft ADR is numbered 55 on its plan branch, but main already has an ADR 55 (a file at its size limit is split by plan). So F180's page shows that title wherever it names 'ADR 55': 'ADR 55, Python files have a size limit and no…'. Accepting it gives it a free number, but until then the thread reads wrong. Suggested fix: a page should name a draft ADR by the file on its own plan branch. Text for the Plant box: 'A draft ADR on a plan branch is named on its thread with the title of main's ADR of the same number (F180's 55 shows as the size-limit ADR): name drafts from their own branch, or number them past main's and every plan branch's.'
>    Action: You paste it into Plant. For F180 itself, I'll renumber its draft the next time I reply there.
> 8. **Before and after pictures**: The card lists /planning/f307 and /planning/f180, the two pages that change. The review will take pictures of both and compare them with the mock-up.
>    Action: Nothing to do.
>
> Proposals:
> - F311: split a wrong merge back out, and merge only the same ask (plan)
> - Split it back, on the merged-away and the kept card's pages (mockup)

## The lead, 2026-11-27 09:00

> Approved by the owner on 2026-11-27: approved plan/f311: queued f311-01-merge-only-the-same-ask, f311-02-split-request, f311-03-split-button; F311 goes last on the board

## The owner, 2026-12-25 09:12

> I haven't had the need for this in a while but let's see. For sure once we reach the review stage thus is not worth suggesting anymore or even when the milestone has already started growing. I have a milestone done that got merged like 6 times and I get the suggestion to split many times and I have to scroll down to see review

## The lead, 2026-12-25 09:23

> You're right, and I've drafted one small ticket and a mock-up to fix it.
>
> 1. **The split button goes once work has started**: I think the card you mean is F51, When a plan depends on an ADR I have approved. It is done, and six merges sit above its review, five of them with a split button. The button will now show only until the first ticket of the kept card starts, which is when the board tags a card 'growing'. After that it's gone from both cards' pages, through review and done.
>    Action: Ticket f311-04-no-split-once-started (a developer).
> 2. **The merges fold into one line**: Removing the buttons alone would still leave six links above the review. On a card where work has started, two or more merges become one closed line, 'Merged here · 6 cards'. Tap it to see the links. A single merge stays as a plain line. Before work starts, merges stay open with their buttons, because that's when you'd notice a wrong one.
>    Action: In the same ticket. The mock-up shows F51's page and the page of F176, Conversations and proposals can be better bundled, which was merged into it. I couldn't open the mock-up in a browser from here.
> 3. **The cost: a late wrong merge has no undo button**: Cards still get merged into others where work has already started. Yesterday F430, a reply should show without refreshing, went into F265, Planning's top tiles refresh by themselves, which already had tickets done. If a merge like that is wrong, you'd have to plant the idea again. I still recommend your rule: it's simple, nobody has used the split button yet, and the lead is now told to merge only cards that ask for the same thing.
>    Action: Nothing, unless you want the button kept on the merged-away card's own page for these late merges. It would be out of your way there.
>
> Proposals:
> - Merges fold once work has started (mockup)
> - No split once work has started, and merges fold (plan)
