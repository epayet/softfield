# F313: The last attempt shows as attempt 1 after a restart

The planning thread behind F313's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-26 12:56

> 'attempt 1 of 3, the last' that does not make sense

## The lead, 2026-11-26 12:58

> I've drafted a one-ticket fix for this card. The number is wrong because of a runner bug, not because of how the words are put together.
>
> 1. **You're right: it was really attempt 3**: The words come from the job's saved attempt number. The runner counts that number again from 1 each time it starts. Today f199-02-strip had attempts 1 and 2 in one run. Its direction then made it wait, and its last attempt ran in a new run, so it was saved as attempt 1. Its own log file is named opencode-3. Of the last 12 final attempts, 5 were saved as 1 and 1 as 2.
>    Action: Ticket f313-01: save the attempt number the runner already uses for the log, instead of a fresh count.
> 2. **Older jobs stay as they are**: Jobs already saved keep their wrong numbers. They only ever showed while they were running, so correcting them isn't worth a ticket.
>    Action: Nothing.
> 3. **The lead does it, no mock-up**: The fix is in the runner's code, which is protected, so it's a lead ticket written test-first. Nothing on screen changes except the wrong number, so it needs no mock-up.
>    Action: Nothing.
>
> Proposals:
> - F313, The last attempt shows as attempt 1 after a restart (plan)
