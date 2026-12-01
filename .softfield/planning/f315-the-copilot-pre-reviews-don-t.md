# F315: Copilot's pre-review never starts under softfield run

The planning thread behind F315's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-27 07:24

> the copilot pre reviews don't seem to be firing when it should: '[07:23:46] ⏸ [runner] the review of f300-the-factory-project-page-shouldn-t waits for Claude · resumes Mon 16:00 (in 80 h 36)' and in theory pre-review should check according to the queue page (dry run?): 'Next: Copilot's pre-review of F300 (softfield)'

## The lead, 2026-11-30 17:05

> I found the cause: Copilot's pre-review can't start under `softfield run`, which is how the factory runs now. The plan is one lead ticket.
>
> 1. **You read it right: a pre-review was due and never started**: Claude's week read 100% from 27 Nov at 02:52 until Monday 30 Nov at 16:00. So the review of F300, The factory project page shouldn't…, parked at 07:23, and F300 was due a pre-review. The queue page worked it out correctly ('Next: Copilot's pre-review of F300'). The runner just never got to that step. No pre-review has ever run: the database has no pre-review job at all.
>    Action: The fix is in point 2.
> 2. **The cause: `softfield run` never reaches the pre-review step**: The pre-review step sits inside a project's own turn. It only runs when that turn is not a 'once' turn, takes tickets and isn't the fast-lane pass. `softfield run` goes through every project in three passes, and each pass is one of those three kinds. So the step can't run. Only the old single-project `runner run` could reach it. The tests check how a pre-review is chosen and run, but none goes through a whole round.
>    Action: Ticket f315-01: a last pass at the end of each round. Once no project has a lane ticket, a queued job or a ticket that can start, it runs the pre-review of the first project, in your order, that has one due. Projects that are paused, archived or being set up are skipped. That is the order the queue page already shows, so the page and the runner agree again. The broken check comes out, so this rule lives in one place.
> 3. **Move F315 up the board**: It is one lead ticket of about 44 minutes. Last week it would have let Copilot read F300 during the 3½ days Claude was out. Claude has room again since today at 16:00, so nothing is lost if it runs this week. Behind the 158 ready tickets, though, it would only land after Claude's next lockout.
>    Action: After you approve, drag F315 up near the top of the board.
> 4. **No mock-up**: Nothing on screen changes: the queue page already says the right thing. The fix makes the runner do what the page says.
>    Action: None.
> 5. **Copilot's month pace won't block it**: A pre-review is limited to Copilot's monthly pace line. On 27 Nov Copilot had used 13%, and its pace line had stood at 100% since 26 Nov, so it would have been allowed. That limit becomes visible on the Overview with F314, Copilot's month meter shows its pace, like Claude's week. F314 is a related card, not a repeat.
>    Action: None.
>
> Proposals:
> - F315: Copilot's pre-review runs under softfield run (plan)
