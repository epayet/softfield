# F471: A blocked ticket shows on its card's conversation, with a red side

The planning thread behind F471's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-28 05:47

> I don't think the blocked ticket section is helpful in planning. The button to approve fix is filled in only once the lead has looked and the milestone actually shows up twice with a replan below too. The normal replaon has note context behind the fix and the conversation. Let's get rid of the blocked ticket section that'll be simpler and maybe style the milestone a but different conversation if it's about fixing a blocked ticket, like a red side on the unique conversation? Doesn't have to show up first I assume this will make the code simpler

## The lead, 2026-12-28 05:52

> I agree: the section goes. The plan and a mock-up are drafted. I couldn't open the mock-up in a browser here.
>
> 1. **You're right: it's listed twice**: Your desk said 9 this morning, and two of those were the same thing: the blocked ticket f81-13, and the conversation of F81, Bring the factory theme to the older pages, with the replan that fixes it. The section adds little, because the lead always answers. All 26 tickets blocked since 28 October got a reply, more than half of them within 3 minutes.
>    Action: Remove the section. The conversation gets a red side and a line, "Blocked ticket", with the ticket's name and why it stopped. It stays in its normal place in Your answers wanted.
> 2. **What you lose: one tap**: Today you can approve the fix straight from the desk. After this you open the replan first, then approve, as for any other replan. Try again and Set aside stay on the ticket's page, and tapping the red line opens it.
>    Action: Two tickets: a small one adds the red side, then one removes the section with its buttons, script and styles.
> 3. **A blocked ticket can have no conversation**: The runner doesn't ask the lead about a blocked bug, because a bug has no card. You can also archive a conversation while its ticket is still blocked. The section was the only place on the desk that showed these. No bug has been blocked so far, but one would have disappeared from the desk without a word.
>    Action: These get one red row of their own in Your answers wanted, which opens the ticket's page.
> 4. **Is the code simpler?**: Yes, but less than you might hope. The section's part of the page, its script, its styles and four or five fields go. The code that finds the lead's fix stays, because the ticket's own page uses it for its buttons.
>    Action: Nothing more. The ticket's page is the only place left for Try again and Set aside, so I'd keep it.
> 5. **It overlaps F457, A ticket blocked with nothing changed says why**: You approved that card so the job's own words show in this section, on the ticket's page and in the conversation. Its tickets are still waiting in line. If all of it is built first, the part on the desk is thrown away soon after, which wastes some of one small ticket. The rest of that ticket is still needed for the ticket's page.
>    Action: This work waits for F457's last ticket, so neither breaks the other. The words then stay on the ticket's page and in the conversation, not on the desk.
> 6. **Your phone buzzes before there is anything to decide**: When a ticket blocks, your phone says "A ticket needs your decision" at once. A second notification comes when the lead has looked. Once the section is gone, the first one leads to a dashed row with nothing to press.
>    Action: I left it out because it changes the runner, not the page. Plant this if you want it: "When a ticket is blocked and the runner has asked the lead to look, don't notify my phone at the block, only when the lead has answered or couldn't. A blocked bug still notifies at once."
>
> Proposals:
> - A blocked ticket on its card's conversation, Today and Proposed (mockup)
> - Remove the Blocked tickets section and mark the conversation instead (plan)
