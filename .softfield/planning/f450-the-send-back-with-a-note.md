# F450: Approve a plan with a note, and a note box that works on a phone

The planning thread behind F450's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:33

> The send back with a note on mobile the textbox is kinda broken. Also I want to be able to approve with a note and I don't want another round of conversation I trust what changes in planning the lead will do with my information and plant it after taking my note in consideration

## The lead, 2026-12-26 12:28

> I've planned both parts: the note box fixed on a phone, and an "Approve with a note" button that ends the conversation there. There is a rule change to accept, a mock-up and four tickets.
>
> 1. **The note box on a phone: two likely faults**: I found both by reading the code; I can't open a browser here, so I haven't seen them happen. First, the box stays stuck to the bottom of the screen, so the keyboard covers its buttons and the box climbs as you type. Second, once the note is folded, the row of buttons can't wrap, so a long label like "Send 2 changes and a note back" pushes the end of the row out of sight.
>    Action: A small ticket fixes both and doesn't depend on the rest. While the note is open, the box sits in the page after the points, so you can scroll it above the keyboard. If what you saw is something else, tell me here what it looked like.
> 2. **Approve with a note, no second round**: Today, typing anything on a plan takes Approve away, so a note always costs another round. With this, you press "Approve with a note", the lead works your words into the plan and its tickets, and the tickets are queued. Nothing comes back to your desk unless the plan needs you.
>    Action: I read your "plant it" as "queue its tickets". It reuses what Plant and build already does, so it adds no new kind of job, setting or page.
> 3. **It covers comments and picked options too**: You asked for a note. The same trust fits a comment on one point, or picking another option than mine, and both force a second round today. So the button also reads "Approve with 2 changes" or "Approve with 2 changes and a note". Send back stays beside it, for when you want to see the plan again.
>    Action: See both states in the mock-up. I haven't seen the mock-up in a browser.
> 4. **This changes a rule**: The rule for Plant and build says trust covers the lead's first reply only, and any later message waits for your Approve. Approving with a note is a second case of trust, so it needs a new rule.
>    Action: ADR 67, Approve with a note, is drafted. If you turn it down, the phone fix can still go ahead alone.
> 5. **The risk: tickets you haven't read in their final wording**: If the lead misreads your note, you find out at the review, not before the work runs. A question in your note is answered on the thread and doesn't stop the approval.
>    Action: Use Send back when the note could change the whole plan. The lead's reply stays on the thread, so you can still check it.
>
> Proposals:
> - ADR 67: Approve with a note (adr)
> - The review box, today and proposed (mockup)
> - Approve with a note, and the phone's note box (plan)
