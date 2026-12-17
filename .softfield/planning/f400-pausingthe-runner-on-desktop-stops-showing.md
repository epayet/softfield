# F400: Pausing keeps the top bar's job time and attempt, and nothing moves

The planning thread behind F400's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-17 08:21

> pausingthe runner on desktop stops showing the number of attempts and current time it's at, with some layout shifting

## The lead, 2026-12-17 10:36

> I wrote the plan for F400: two developer tickets that fix the cause, with no mock-up because this only brings back what the bar already showed. Both tickets pass pre-flight.
>
> 1. **Why the time and attempt go**: When you press ⏸, the factory doesn't pause straight away. The runner takes the pause only when the job it is on ends, which can be minutes later. During that wait, the code that builds the top bar (factory_status in factory_dashboard/app.py) stops passing on the job's time and attempt once a pause is asked. The job is still running, as its lit dot shows, but the 'Job' plate from F272, The top bar says how long the job has run and which attempt it is, disappears. F272 meant the plate to show whenever the words name a live job, and 'Pausing after f293-01-…' does. So this is a bug, not a missing feature.
>    Action: f400-01: the 'Pausing after …' bar keeps the job's time and attempt until the job ends. Once the pause has taken ('Paused by you since …'), the plate goes, as today.
> 2. **Why the bar jumps**: Two things move it. First, the plate (about 150 px wide) leaves at the next refresh, which f400-01 fixes. Second, the script that runs when you press the button removes the ⏸ sign at once, so the bar shrinks by the sign's width and grows again when ▶ arrives at the next refresh. That script also wipes the job line and the 'Computer on …' line from the words you open on a phone with a tap.
>    Action: f400-02: the sign stays where it is, dimmed and not pressable, until the next refresh turns it into ▶. A press changes only the sentence, so the phone's lines stay. The two tests that check the sign is gone now check that it is there and disabled.
> 3. **What still changes when you press**: The words still switch from 'Running: …' to 'Pausing after …', with the dashed orange edge. That is the 'on its way' signal you asked for (owner, 2026-10-07), and the change in length is a few characters. I'd keep it. If even that bothers you, the alternative is to keep 'Running: …' and add a small 'pausing' tag after the plate. That says less, so I don't recommend it.
>    Action: None, unless you want the tag.
> 4. **No mock-up**: Nothing new appears on the page. The fix puts back the plate F272 already draws for a running job and stops the sign moving. The pages it touches are still listed under 'Before and after' (/ and /planning), so the review takes pictures of them.
>    Action: None. Ask if you want a picture anyway.
> 5. **Who builds it, and when**: These are two small developer tickets that don't depend on each other and follow F272's tests. The plan is in the card doc with Decisions D1–D3. Nothing is queued until you approve.
>    Action: Approve to queue f400-01 and f400-02.
>
> Proposals:
> - F400: pausing keeps the job plate and the bar still (plan)
